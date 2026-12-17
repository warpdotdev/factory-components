#!/usr/bin/env python3
"""Validate hosted skills in a Git commit before staging or production publication."""

import argparse
import re
import subprocess

import yaml


class ValidationError(ValueError):
    pass


class CatalogLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValidationError('YAML mapping keys must be strings')
            if key in mapping:
                raise ValidationError(f'duplicate YAML key {key!r}')
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


# Use YAML 1.2 boolean spellings so that valid slugs such as "on" remain strings.
CatalogLoader.yaml_implicit_resolvers = {
    key: [rule for rule in rules if rule[0] != 'tag:yaml.org,2002:bool']
    for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
CatalogLoader.add_implicit_resolver(
    'tag:yaml.org,2002:bool',
    re.compile(r'^(?:true|True|TRUE|false|False|FALSE)$'),
    list('tTfF'),
)

NUM = r'(?:0|[1-9][0-9]*)'
PRERELEASE_ID = rf'(?:{NUM}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)'
VERSION = re.compile(rf'({NUM})\.({NUM})\.({NUM})(?:-{PRERELEASE_ID}(?:\.{PRERELEASE_ID})*)?')
SKILL_DIR = re.compile(rf'([a-z0-9]+(?:-[a-z0-9]+)*)(?:@({NUM}))?')
UINT64_MAX = str(2**64 - 1)
REGULAR_MODES = {'100644', '100755'}


def git(*args):
    return subprocess.check_output(['git', *args])


def read_tree(ref):
    commit = git('rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}').strip()
    entries = git('ls-tree', '-r', '-t', '-z', commit.decode('ascii'), '--',
                  'catalog.yaml', 'skills', 'changelog/skills')
    tree = {}
    for entry in entries.split(b'\0')[:-1]:
        metadata, path_bytes = entry.split(b'\t', 1)
        path = path_bytes.decode('utf-8', errors='surrogateescape')
        if ('\\' in path or not path.isprintable()
                or any(part in {'', '.', '..'} for part in path.split('/'))):
            raise ValidationError(f'noncanonical Git path {path!r}')
        mode, _, oid = metadata.decode('ascii').split()
        tree[path] = (mode, oid)
    return tree


def read_text(tree, path):
    entry = tree.get(path)
    if not entry or entry[0] not in REGULAR_MODES:
        raise ValidationError(f'{path}: expected a regular file')
    try:
        text = git('cat-file', 'blob', entry[1]).decode('utf-8')
    except UnicodeDecodeError:
        raise ValidationError(f'{path}: expected UTF-8 text') from None
    if '\0' in text:
        raise ValidationError(f'{path}: NUL bytes are not allowed')
    return text


def read_yaml(text, path):
    try:
        for token in yaml.scan(text, Loader=CatalogLoader):
            if isinstance(token, (yaml.AnchorToken, yaml.AliasToken, yaml.TagToken)):
                raise ValidationError('YAML anchors, aliases, and explicit tags are not allowed')
        value = yaml.load(text, Loader=CatalogLoader)
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        raise ValidationError(f'{path}: {error}') from None
    if not isinstance(value, dict):
        raise ValidationError(f'{path}: expected a YAML mapping')
    return value


def read_catalog(tree):
    manifest = read_yaml(read_text(tree, 'catalog.yaml'), 'catalog.yaml')
    if manifest.get('schemaVersion') != 'v1alpha1' or manifest.keys() - {'schemaVersion', 'skills'}:
        raise ValidationError('catalog.yaml: expected schemaVersion: v1alpha1 and an optional skills mapping')
    skills = manifest.get('skills', {})
    if not isinstance(skills, dict):
        raise ValidationError('catalog.yaml: skills must be a mapping')
    return skills


def skill_dirs(tree):
    dirs = set()
    for path, (mode, _) in tree.items():
        parts = path.split('/')
        if parts[0] != 'skills':
            continue
        if mode not in (REGULAR_MODES | {'040000'}):
            raise ValidationError(f'{path}: symlinks, gitlinks, and other non-regular entries are not allowed')
        if len(parts) <= 2 and mode != '040000':
            raise ValidationError(f'{path}: expected a skill directory')
        if len(parts) == 2:
            dirs.add(parts[1])
        if len(parts) > 3 and parts[-1] == 'SKILL.md':
            raise ValidationError(f'{path}: nested skill roots are not allowed')
    return dirs


def check_frontmatter(tree, path, slug):
    lines = read_text(tree, path).split('\n')
    lines = [line.removesuffix('\r') for line in lines]
    if lines[0] != '---' or '---' not in lines[1:]:
        raise ValidationError(f'{path}: expected YAML frontmatter bounded by ---')
    frontmatter = read_yaml('\n'.join(lines[1:lines.index('---', 1)]), path)
    if frontmatter.get('name') != slug:
        raise ValidationError(f'{path}: frontmatter name must match logical slug {slug!r}')
    description = frontmatter.get('description')
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        raise ValidationError(f'{path}: description must be nonempty text of at most 1024 characters')


def fits_uint64(number):
    return (len(number), number) <= (len(UINT64_MAX), UINT64_MAX)


def validate(ref, target):
    tree = read_tree(ref)
    skills = read_catalog(tree)
    dirs = skill_dirs(tree)
    missing = sorted(skills.keys() - dirs)
    orphaned = sorted(dirs - skills.keys())
    if missing or orphaned:
        raise ValidationError(f'catalog.yaml and skills/ must match: missing directories {missing}; '
                              f'unlisted directories {orphaned}')

    seen = {}
    for directory, entry in sorted(skills.items()):
        match = SKILL_DIR.fullmatch(directory)
        if not match or len(match[1]) > 64:
            raise ValidationError(f'skills/{directory}: expected a canonical <name> or <name>@<major>')
        slug, major = match.groups()
        if not isinstance(entry, dict) or entry.keys() != {'version'}:
            raise ValidationError(f'catalog.yaml: skills.{directory} must contain only version')
        version = entry['version']
        parsed = VERSION.fullmatch(version) if isinstance(version, str) else None
        if not parsed or not all(fits_uint64(part) for part in parsed.groups()):
            raise ValidationError(f'catalog.yaml: skills.{directory} has invalid canonical SemVer {version!r}')
        if major is not None and major != parsed[1]:
            raise ValidationError(f'catalog.yaml: skills.{directory} version {version} must match major @{major}')

        identity = (slug, version)
        if identity in seen:
            raise ValidationError(f'{seen[identity]} and {directory} both publish {slug}@{version}')
        seen[identity] = directory
        check_frontmatter(tree, f'skills/{directory}/SKILL.md', slug)
        if target == 'release':
            note = f'changelog/skills/{slug}/{version}.md'
            if not read_text(tree, note).strip():
                raise ValidationError(f'{note}: release note must not be empty')
    return len(skills)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ref', nargs='?', default='HEAD', help='candidate commit or ref (default: HEAD)')
    parser.add_argument('--target', choices=('main', 'release'), default='main',
                        help='publication branch; release requires release notes (default: main)')
    args = parser.parse_args()
    try:
        count = validate(args.ref, args.target)
    except (ValidationError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Hosted skills validation failed: {error}\n')
    print(f'Validated {count} hosted skill entries for {args.target}.')


if __name__ == '__main__':
    main()
