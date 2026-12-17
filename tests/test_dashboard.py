import json
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import pytest

from robonav.dashboard import make_server, solve


@pytest.fixture
def local_server():
    with make_server(0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def test_solve_real_planners_and_unreachable():
    a = solve({"map": "S~~G\n....", "algorithm": "astar"})
    b = solve({"map": "S~~G\n....", "algorithm": "bfs"})
    assert a["plan"]["cost"] == 5 and b["plan"]["cost"] == 7
    assert a["states"][-1]["position"] == [0, 3]
    assert solve({"map": "S#G", "algorithm": "astar"})["states"] == []


@pytest.mark.parametrize("payload", [
    {}, {"map": 1, "algorithm": "astar"}, {"map": "SG", "algorithm": "none"},
    {"map": "S"+"."*32+"G", "algorithm": "astar"},
    {"map": "S?G", "algorithm": "astar"},
])
def test_validation(payload):
    with pytest.raises(ValueError):
        solve(payload)


def test_http_assets_and_api(local_server):
    with urlopen(local_server + "/") as res:
        assert "Navigation lab" in res.read().decode()
        assert "frame-ancestors 'none'" in res.headers["Content-Security-Policy"]
    for path in ("/app.js", "/style.css"):
        with urlopen(local_server+path) as res:
            assert res.status == 200 and len(res.read()) > 100
    with urlopen(local_server + "/api/presets") as res:
        assert len(json.load(res)) == 4
    req = Request(local_server+"/api/plan", data=b'{"map":"SG","algorithm":"astar"}',
                  headers={"Content-Type":"application/json"})
    with urlopen(req) as res:
        assert json.load(res)["plan"]["cost"] == 1


@pytest.mark.parametrize("path,headers,data,status", [
    ("/api/plan", {"Content-Type":"application/json"}, b'{}', 400),
    ("/api/plan", {"Content-Type":"application/json"}, b' '*16385, 400),
    ("/api/plan", {"Content-Type":"text/plain"}, b'{}', 400),
    ("/api/plan", {"Content-Type":"application/json","Origin":"https://example.com"}, b'{}', 403),
    ("/", {"Host":"example.com"}, None, 403),
    ("/../README.md", {}, None, 404),
])
def test_invalid_requests(local_server,path,headers,data,status):
    with pytest.raises(HTTPError) as exc:
        urlopen(Request(local_server+path, data=data, headers=headers))
    assert exc.value.code == status


def test_compare_same_map_and_independent_routes(local_server):
    req = Request(local_server+"/api/compare", data=b'{"map":"S~~G\\n...."}',
                  headers={"Content-Type":"application/json"})
    with urlopen(req) as res:
        results = json.load(res)
    assert set(results) == {"bfs", "dijkstra", "astar"}
    assert {tuple(result["map"]) for result in results.values()} == {("S~~G", "....")}
    assert results["bfs"]["plan"]["cost"] == 7
    assert results["dijkstra"]["plan"]["cost"] == results["astar"]["plan"]["cost"] == 5
    for result in results.values():
        assert result["states"][-1]["cost_so_far"] == result["plan"]["cost"]


def test_compare_validation_and_unreachable(local_server):
    req = Request(local_server+"/api/compare", data=b'{"map":"S#G"}',
                  headers={"Content-Type":"application/json"})
    with urlopen(req) as res:
        assert all(not r["plan"]["found"] for r in json.load(res).values())
    req = Request(local_server+"/api/compare", data=b'{"map":"SG","algorithm":"astar"}',
                  headers={"Content-Type":"application/json"})
    with pytest.raises(HTTPError) as exc:
        urlopen(req)
    assert exc.value.code == 400


@pytest.mark.parametrize("raw", [b'{"map":"SG","map":"S#G","algorithm":"astar"}',
                                b'{"map":"SG","algorithm":NaN}',
                                b'{"map":"SG","algorithm":1e309}'])
def test_ambiguous_and_nonfinite_http_input(local_server, raw):
    req = Request(local_server+"/api/plan",data=raw,headers={"Content-Type":"application/json"})
    with pytest.raises(HTTPError) as exc:
        urlopen(req)
    assert exc.value.code == 400


def test_container_binding_is_explicit_and_preserves_host_policy():
    from robonav.dashboard import make_server
    with make_server(0) as server:
        assert server.server_address[0] == "127.0.0.1"
    with make_server(0, container_bind=True) as server:
        assert server.server_address[0] == "0.0.0.0"
    with pytest.raises(ValueError):
        make_server(0, container_bind="true")
