"""Executable Discover UI regressions; no console or external API access."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_discovery_renders_every_search_result_without_blocker_ui():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node required for executable UI checks")
    html = (ROOT / "webapp/static/companion.html").read_text()
    source = (ROOT / "webapp/static/companion.js").read_text()
    assert 'id="hide-incompatible"' not in html
    assert 'id="compatibility-summary"' not in html
    assert "known blocker" not in html.casefold()
    assert "known incompatible" not in html.casefold()
    assert "known blocker" not in source.casefold()
    assert "known incompatible" not in source.casefold()
    assert "function compatibility(" not in source
    assert "check-walls" not in source

    render = source[source.index("function renderDiscovery()"):source.index("function showDetails(")]
    program = r'''
const vm=require('vm'),assert=require('assert');
const elements={
 results:{innerHTML:''},'page-number':{textContent:''},previous:{disabled:false},
 next:{disabled:false}
};
const ctx=vm.createContext({
 state:{maps:[{id:'map-a',unsupported:true},{id:'map-b',unsupported:false}],page:0},
 $:(id)=>elements[id],
 card:(map)=>`<article data-map="${map.id}"></article>`,
 updateQueueButtons:()=>{}
});
vm.runInContext(JSON.parse(process.argv[1]),ctx);
vm.runInContext('renderDiscovery()',ctx);
assert(elements.results.innerHTML.includes('map-a'));
assert(elements.results.innerHTML.includes('map-b'));
assert.equal((elements.results.innerHTML.match(/<article/g)||[]).length,2);
assert(!elements.results.innerHTML.includes('known'));
console.log('all Discover results rendered');
'''
    result = subprocess.run(
        [node, "-e", program, json.dumps(render)],
        text=True,
        capture_output=True,
        check=True,
    )
    assert "all Discover results rendered" in result.stdout


def test_no_placeholder_play_download_metrics_or_default_checkboxes():
    source = (ROOT / "webapp/static/companion.js").read_text()
    assert "stats.downloads" not in source
    assert "stats.plays" not in source
    assert "data-select-song" not in source
    assert "editingSelection: false" in source
    assert "data-song-tile=" in source
    assert '" ", "Enter"' in source
