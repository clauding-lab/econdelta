"""Integration test for fetch_html."""
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError

import fetchers.html_fetcher as html_fetcher
from fetchers.html_fetcher import _is_challenge, fetch_html


@pytest.fixture
def fixture_page(tmp_path: Path) -> str:
    p = tmp_path / "page.html"
    p.write_text("<html><body><table id='rates'><tr><td>USD/BDT</td><td>122.5</td></tr></table></body></html>")
    return p.as_uri()


def test_is_challenge_detects_akamai_pardon_marker():
    html = "<html><body>Pardon Our Interruption... Your support ID is: 12345.</body></html>"
    assert _is_challenge(html) is True


def test_is_challenge_detects_support_id_marker():
    html = "Please enable JavaScript. Your support ID is: 99999."
    assert _is_challenge(html) is True


def test_is_challenge_returns_false_for_real_content():
    html = "<html><body><table><tr><td>USD/BDT</td><td>122.5</td></tr></table></body></html>"
    assert _is_challenge(html) is False


def test_fetch_html_writes_snapshot_and_returns_result(fixture_page, tmp_path):
    snap_dir = tmp_path / "snaps"
    fr = fetch_html(url=fixture_page, indicator_id="usd_bdt_test", snapshot_dir=snap_dir)
    assert fr.indicator_id == "usd_bdt_test"
    assert fr.artifact_type == "html"
    assert fr.artifact_path.exists()
    assert "USD/BDT" in fr.artifact_path.read_text()
    assert len(fr.sha256) == 64
    assert fr.cache_hit is False


def test_fetch_html_detects_cache_hit_on_unchanged_content(fixture_page, tmp_path):
    snap_dir = tmp_path / "snaps"
    fetch_html(url=fixture_page, indicator_id="usd_bdt_test", snapshot_dir=snap_dir)
    fr2 = fetch_html(url=fixture_page, indicator_id="usd_bdt_test", snapshot_dir=snap_dir)
    assert fr2.cache_hit is True


# A stand-in for DataTables 2.x (BB serves 2.3.8): only the calls the fetcher
# makes -- DataTable.tables(), new DataTable.Api(node), page.info(), page.len().draw().
# The same calls were run against the live monetarysurvey page on 2026-12-26.
_PAGED_PAGE = """<html><body><table id="t"><tbody></tbody></table><script>
const ROWS = Array.from({length: 19}, (_, i) => "row-" + (i + 1) + "-end");
const SERVER_SIDE = %(server_side)s, BROKEN = %(broken)s;
let len = 10;
const node = document.getElementById("t");
function draw() {
  const shown = len === -1 ? ROWS : ROWS.slice(0, len);
  node.tBodies[0].innerHTML = shown.map(r => "<tr><td>" + r + "</td></tr>").join("");
}
function page() {}
page.info = () => ({pages: len === -1 ? 1 : 2, end: len === -1 ? 19 : len,
                    recordsDisplay: 19, serverSide: SERVER_SIDE});
page.len = (n) => { if (BROKEN) throw new Error("boom"); len = n; return {draw}; };
window.DataTable = {tables: () => [node], Api: function () { this.page = page; }};
draw();
</script></body></html>"""


def _paged_page(tmp_path: Path, *, server_side: str = "false", broken: str = "false") -> str:
    p = tmp_path / "paged.html"
    p.write_text(_PAGED_PAGE % {"server_side": server_side, "broken": broken})
    return p.as_uri()


def _rows_captured(url: str, tmp_path: Path) -> int:
    fr = fetch_html(url=url, indicator_id="paged_test", snapshot_dir=tmp_path / "snaps")
    return fr.artifact_path.read_text().count("<tr><td>row-")


def test_fetch_html_captures_every_row_of_a_paged_table(tmp_path):
    assert _rows_captured(_paged_page(tmp_path), tmp_path) == 19


@pytest.mark.parametrize("fault", [{"server_side": "true"}, {"broken": "true"}])
def test_a_table_that_cannot_be_expanded_is_logged_and_still_saved(tmp_path, caplog, fault):
    with caplog.at_level("WARNING", logger="html_fetcher"):
        assert _rows_captured(_paged_page(tmp_path, **fault), tmp_path) == 10
    assert "paged_test" in caplog.text
    assert "10 of 19" in caplog.text


def test_a_page_with_nothing_to_expand_is_not_read_again(tmp_path):
    """Every HTML indicator uses fetch_html: one that moves on during the check
    must keep the good copy already in hand."""
    p = tmp_path / "moving.html"
    p.write_text("""<html><body><p>USD/BDT 122.5</p><script>
    window.DataTable = {tables: () => { document.body.innerHTML = "<p>blank</p>"; return []; }};
    </script></body></html>""")
    fr = fetch_html(url=p.as_uri(), indicator_id="moving", snapshot_dir=tmp_path / "snaps")
    assert "<p>USD/BDT 122.5</p>" in fr.artifact_path.read_text()


def test_a_failed_second_read_keeps_the_first_copy(caplog):
    class Page:
        def evaluate(self, _js):
            return {"expanded": True, "incomplete": []}

        def content(self):
            raise PlaywrightError("page is navigating")

    with caplog.at_level("WARNING", logger="html_fetcher"):
        assert html_fetcher._with_all_table_rows(Page(), "<p>good</p>", "x") == "<p>good</p>"
    assert "navigating" in caplog.text
