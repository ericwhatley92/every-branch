from everybranch.devtools.storage import VersionedStaticFilesStorage


def test_static_urls_carry_the_file_version_in_development():
    url = VersionedStaticFilesStorage().url("img/everybranch-mark.svg")
    assert url.startswith("/static/img/everybranch-mark.svg?v=")


def test_unknown_files_get_a_plain_url():
    assert VersionedStaticFilesStorage().url("img/missing.svg") == "/static/img/missing.svg"
