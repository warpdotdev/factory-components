import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


VALIDATOR = Path(__file__).with_name('validate_skills.py').resolve()
CATALOG = 'schemaVersion: v1alpha1\n'
SKILL = '---\nname: code-review\ndescription: Review changes.\n---\n\n# Review\n'
ROOT = 'skills/code-review'


class ValidateSkillsTest(unittest.TestCase):
    def setUp(self):
        repo = tempfile.TemporaryDirectory()
        self.addCleanup(repo.cleanup)
        self.repo = Path(repo.name)
        self.git('init', '--quiet')

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.repo).decode().strip()

    def write(self, path, content):
        path = self.repo / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode('utf-8'))

    def catalog(self, *entries):
        self.write('catalog.yaml', CATALOG + 'skills:\n' + '\n'.join(f'  {entry}' for entry in entries) + '\n')

    def fixture(self):
        self.catalog("code-review: {version: '2.1.0'}")
        self.write(f'{ROOT}/SKILL.md', SKILL)

    def commit(self):
        self.git('add', '--all')
        return self.commit_index()

    def commit_index(self):
        identity = 'Test <test@example.invalid> 1000000000 +0000'
        raw = f"tree {self.git('write-tree')}\nauthor {identity}\ncommitter {identity}\n\nfixture\n"
        oid = subprocess.check_output(
            ['git', 'hash-object', '-w', '-t', 'commit', '--stdin'],
            input=raw, cwd=self.repo, text=True,
        ).strip()
        self.git('update-ref', 'HEAD', oid)
        return oid

    def run_validator(self, target='main', ref='HEAD'):
        return subprocess.run(
            [sys.executable, str(VALIDATOR), '--target', target, ref],
            cwd=self.repo, capture_output=True, text=True, check=False,
        )

    def assert_invalid(self, message, ref=None):
        result = self.run_validator(ref=ref or self.commit())
        self.assertEqual(result.returncode, 1, result)
        self.assertIn(message, result.stderr)

    def test_pre_skills_catalog(self):
        self.write('catalog.yaml', CATALOG)
        self.commit()
        self.assertEqual(self.run_validator().returncode, 0)

    def test_current_and_maintenance_lines(self):
        self.catalog("code-review: {version: '2.1.0-rc.1'}", "'code-review@1': {version: '1.9.4'}")
        self.write(f'{ROOT}/SKILL.md', SKILL)
        self.write(f'{ROOT}/references/example.bin', b'\xff\0')
        self.write(f'{ROOT}@1/SKILL.md', SKILL.replace('\n', '\r\n'))
        self.write('changelog/skills/code-review/2.1.0-rc.1.md', 'Clarify review criteria.\n')
        self.write('changelog/skills/code-review/1.9.4.md', 'Backport the clarification.\n')
        ref = self.commit()
        (self.repo / f'{ROOT}/SKILL.md').unlink()
        result = self.run_validator('release', ref)
        self.assertEqual(result.returncode, 0, result)
        self.assertIn('Validated 2', result.stdout)

    def test_staging_does_not_require_release_note(self):
        self.fixture()
        self.commit()
        self.assertEqual(self.run_validator().returncode, 0)
        result = self.run_validator('release')
        self.assertEqual(result.returncode, 1, result)
        self.assertIn('changelog/skills/code-review/2.1.0.md: expected a regular file', result.stderr)

    def test_orphaned_directory(self):
        self.write('catalog.yaml', CATALOG)
        self.write(f'{ROOT}/SKILL.md', SKILL)
        self.assert_invalid("unlisted directories ['code-review']")

    def test_catalog_without_matching_directory(self):
        self.catalog("code-review: {version: '2.1.0'}")
        self.assert_invalid("missing directories ['code-review']")

    def test_missing_root_skill(self):
        self.catalog("code-review: {version: '2.1.0'}")
        self.write(f'{ROOT}/references/guide.md', 'A companion.')
        self.assert_invalid(f'{ROOT}/SKILL.md: expected a regular file')

    def test_invalid_root_utf8(self):
        self.fixture()
        self.write(f'{ROOT}/SKILL.md', SKILL.encode() + b'\xff')
        self.assert_invalid('expected UTF-8 text')

    def test_name_is_logical_slug(self):
        self.catalog("'code-review@1': {version: '1.9.4'}")
        self.write(f'{ROOT}@1/SKILL.md', SKILL.replace('name: code-review', 'name: code-review@1'))
        self.assert_invalid("frontmatter name must match logical slug 'code-review'")

    def test_description_constraints(self):
        self.fixture()
        for description in ("'  '", 'true', 'x' * 1025):
            with self.subTest(description=description[:20]):
                self.write(f'{ROOT}/SKILL.md', SKILL.replace('Review changes.', description))
                self.assert_invalid('description must be nonempty text of at most 1024 characters')

    def test_symlink_inside_package(self):
        self.fixture()
        (self.repo / f'{ROOT}/companion').symlink_to('SKILL.md')
        self.assert_invalid('companion: symlinks, gitlinks')

    def test_gitlink_inside_package(self):
        self.fixture()
        oid = self.commit()
        self.git('update-index', '--add', '--cacheinfo', f'160000,{oid},{ROOT}/companion')
        self.assert_invalid('companion: symlinks, gitlinks', ref=self.commit_index())

    def test_nested_skill_root(self):
        self.fixture()
        self.write(f'{ROOT}/references/nested/SKILL.md', SKILL)
        self.assert_invalid('nested skill roots')

    def test_noncanonical_companion_path(self):
        self.fixture()
        self.write(f'{ROOT}/references\\\\guide.md', 'A companion.')
        self.assert_invalid('noncanonical Git path')

    def test_invalid_maintenance_directory(self):
        self.catalog("'code-review@01': {version: '1.9.4'}")
        self.write(f'{ROOT}@01/SKILL.md', SKILL)
        self.assert_invalid('expected a canonical <name> or <name>@<major>')

    def test_invalid_catalog_version(self):
        self.fixture()
        for version in ('v2.1.0', '2.1.0-01', '2.1.0+build'):
            with self.subTest(version=version):
                self.catalog(f"code-review: {{version: '{version}'}}")
                self.assert_invalid('invalid canonical SemVer')

    def test_mismatching_maintenance_major(self):
        self.catalog("'code-review@1': {version: '2.1.0'}")
        self.write(f'{ROOT}@1/SKILL.md', SKILL)
        self.assert_invalid('version 2.1.0 must match major @1')

    def test_duplicate_identity(self):
        self.catalog("code-review: {version: '1.9.4'}", "'code-review@1': {version: '1.9.4'}")
        self.write(f'{ROOT}/SKILL.md', SKILL)
        self.write(f'{ROOT}@1/SKILL.md', SKILL)
        self.assert_invalid('both publish code-review@1.9.4')

    def test_duplicate_yaml_entry(self):
        self.catalog("code-review: {version: '2.1.0'}", "code-review: {version: '2.2.0'}")
        self.assert_invalid("duplicate YAML key 'code-review'")

    def test_catalog_entry_cannot_override_package_source(self):
        self.fixture()
        self.catalog("code-review: {version: '2.1.0', path: elsewhere}")
        self.assert_invalid('must contain only version')
