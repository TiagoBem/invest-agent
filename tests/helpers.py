import shutil
import tempfile
from pathlib import Path

from agent import pipeline, sources as S
from agent.adapters import treasury as TSY
from agent.common.fetch import FetchResult
from tests import fixture_data as FD

REPO = Path(__file__).resolve().parent.parent
TEST_ASSUMPTIONS = Path(__file__).parent / "fixtures" / "assumptions_TST.json"


class FakeFetcher:
    def __init__(self, mapping):
        self.mapping = mapping

    def __call__(self, url, headers=None, **kw):
        v = self.mapping.get(url)
        if v is None:
            return FetchResult(url, "network_error", None, None, "network_error: not in fixture", 1, 1)
        if isinstance(v, FetchResult):
            return v
        return FetchResult(url, "ok", 200, v, None, 1, 1)


def fixture_mapping(price=30.0):
    return {S.sec_companyfacts_url(1): FD.as_bytes(FD.build_companyfacts()),
            S.sec_submissions_url(1): FD.as_bytes(FD.build_submissions()),
            S.yahoo_chart_url("TST"): FD.as_bytes(FD.build_yahoo_chart(price)),
            TSY.url(2025): FD.TREASURY_CSV}


class TempBase:
    def __enter__(self):
        self.d = Path(tempfile.mkdtemp(prefix="invest-agent-test-"))
        return self.d

    def __exit__(self, *a):
        shutil.rmtree(self.d)


def build_fixture_bundle(base: Path, as_of="2025-06-01", price=30.0):
    pipeline.fetch_inputs(base, "TST", "1", as_of, fetcher=FakeFetcher(fixture_mapping(price)))
    return pipeline.analyze(base, "TST", "1", as_of, TEST_ASSUMPTIONS)
