import urllib.request
import urllib.error
import urllib.parse
import json
import logging
import re
import time
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict

USER_AGENT = "SoundLabMusicApp/1.0 (music-analysis-mvp@local)"

log = logging.getLogger(__name__)

# 재시도 정책: 일시 오류만. 403 등 차단은 재시도/우회하지 않는다.
_RETRYABLE_STATUS = {429, 502, 503, 504}
_MAX_RETRIES = 2
_CACHE_TTL = 600  # 초
_CACHE: Dict[str, Any] = {}


def _host(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc


def _retry_after(err: "urllib.error.HTTPError") -> Optional[float]:
    """Retry-After 헤더(초 단위 숫자)가 있으면 그 값을 쓴다. 최대 10초."""
    try:
        value = err.headers.get("Retry-After") if err.headers else None
        return min(float(value), 10.0) if value else None
    except (TypeError, ValueError):
        return None


class ExternalServiceError(Exception):
    """외부 데이터 서버(MusicBrainz, Wikipedia)에 연결하지 못한 경우 (네트워크 단절, 타임아웃, 5xx 등)"""


def escape_lucene(text: str) -> str:
    """MusicBrainz Lucene 쿼리의 큰따옴표/역슬래시를 이스케이프한다 (곡명에 따옴표가 있어도 쿼리가 깨지지 않도록)."""
    return text.replace("\\", "\\\\").replace('"', '\\"')

@dataclass
class CollectedFact:
    category: str        # 'meta', 'production', 'personnel', 'composition'
    field: str           # 'Release Date', 'Producer', 'Studio', 'Key/Tempo' 등
    value: str
    source_name: str     # 'MusicBrainz', 'Wikipedia' 등
    source_url: str
    is_official: bool = True

@dataclass
class TrackContext:
    query_title: str
    query_artist: str
    official_title: str
    official_artist: str
    release_date: Optional[str]
    genres: List[str]
    facts: List[CollectedFact]
    article_snippets: List[str]
    sources: List[str]
    cover_url: Optional[str] = None  # Cover Art Archive 앨범 이미지 (없으면 None)

def clean_wikitext_value(text: str) -> str:
    """위키마크업 텍스트를 읽기 쉬운 일반 문자열로 정제"""
    # 1. <ref> 태그 제거
    t = re.sub(r'<ref[^>]*>.*?</ref>', '', text, flags=re.DOTALL | re.IGNORECASE)
    t = re.sub(r'<ref[^>]*/>', '', t, flags=re.IGNORECASE)
    
    # 2. 날짜 템플릿 처리 {{Start date|1991|9|10}}
    t = re.sub(r'\{\{(?:start date|film date|release date)[^\|]*\|(\d+)\|(\d+)\|(\d+)[^\}]*\}\}', r'\1-\2-\3', t, flags=re.IGNORECASE)
    
    # 3. 리스트 템플릿 처리 {{hlist|...}}, {{ubl|...}}
    def repl_list(m):
        content = m.group(1)
        items = [i.strip() for i in content.split('|') if '=' not in i and i.strip()]
        return ', '.join(items)
        
    t = re.sub(r'\{\{(?:hlist|flatlist|flat list|ubl|plainlist)\|(.*?)\}\}', repl_list, t, flags=re.DOTALL | re.IGNORECASE)
    
    # 4. 위키 링크 [[링크|표시텍스트]] 또는 [[표시텍스트]]
    t = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]+)\]\]', r'\1', t)
    
    # 5. 남은 중괄호 템플릿 제거
    t = re.sub(r'\{\{[^\}]*\}\}', '', t)
    
    # 6. HTML 태그 제거
    t = re.sub(r'<[^>]+>', '', t)
    
    # 7. 마크다운 기호 및 여백 정제
    t = re.sub(r'[\*\#]', '', t)
    return ' '.join(t.split()).strip()

class MusicDataCollector:
    """공식 API 및 위키백과를 직접 조회하여 봇 차단 없이 팩트 데이터를 수집하는 엔진"""

    def __init__(self):
        self.headers = {"User-Agent": USER_AGENT}

    def _http_get_json(self, url: str) -> Optional[Dict[str, Any]]:
        """JSON 조회.

        - 일시 오류(429, 502, 503, 504, 네트워크 오류)만 제한적으로 재시도한다 (최대 2회, 지수 대기, Retry-After 존중).
        - 403 등 차단 응답은 재시도하지 않는다. 접근 제한을 우회하지 않는다.
        - 최종 실패는 ExternalServiceError. 응답 파싱 실패만 None.
        - 같은 URL은 짧게 캐시한다 (외부 API 부하 감소).
        """
        now = time.time()
        cached = _CACHE.get(url)
        if cached and now - cached[0] < _CACHE_TTL:
            return cached[1]

        body = None
        last_error = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    body = resp.read().decode("utf-8")
                break
            except urllib.error.HTTPError as e:
                last_error = e
                log.warning("external http %s on %s (attempt %d)", e.code, _host(url), attempt + 1)
                if e.code not in _RETRYABLE_STATUS or attempt == _MAX_RETRIES:
                    raise ExternalServiceError(f"HTTP {e.code} from {_host(url)}") from e
                wait = _retry_after(e) or (1.5 * (2 ** attempt))
            except Exception as e:  # 네트워크 오류, 타임아웃
                last_error = e
                log.warning("external error %s on %s (attempt %d)", type(e).__name__, _host(url), attempt + 1)
                if attempt == _MAX_RETRIES:
                    raise ExternalServiceError(f"{type(e).__name__} on {_host(url)}") from e
                wait = 1.5 * (2 ** attempt)
            time.sleep(min(wait, 10.0))

        if body is None:
            raise ExternalServiceError(str(last_error))
        try:
            data = json.loads(body)
        except ValueError:
            return None
        _CACHE[url] = (time.time(), data)
        return data

    def query_musicbrainz(self, title: str, artist: str) -> Dict[str, Any]:
        """MusicBrainz 오픈 API에서 공식 발매 정보 및 메타데이터 조회"""
        clean_title = re.sub(r'[\(\[\{].*?[\)\]\}]', '', title).strip()
        clean_artist = re.sub(r'[\(\[\{].*?[\)\]\}]', '', artist).strip()
        # 곡명/아티스트에 따옴표가 있어도 쿼리가 깨지지 않도록 이스케이프
        query = f'recording:"{escape_lucene(clean_title)}" AND artist:"{escape_lucene(clean_artist)}"'
        encoded_query = urllib.parse.quote(query)
        url = f"https://musicbrainz.org/ws/2/recording?query={encoded_query}&fmt=json&limit=3"

        data = self._http_get_json(url)
        if not data or not data.get("recordings"):
            query = f"recording:{escape_lucene(clean_title)} AND artist:{escape_lucene(clean_artist)}"
            url = f"https://musicbrainz.org/ws/2/recording?query={urllib.parse.quote(query)}&fmt=json&limit=3"
            data = self._http_get_json(url)

        results = {
            "found": False,
            "title": title,
            "artist": artist,
            "release_date": None,
            "tags": [],
            "releases": [],
            "source_url": None,
        }

        if data and data.get("recordings"):
            rec = data["recordings"][0]
            results["found"] = True
            results["title"] = rec.get("title", title)
            artists = rec.get("artist-credit", [])
            if artists:
                results["artist"] = artists[0].get("name", artist)
            results["release_date"] = rec.get("first-release-date")
            results["source_url"] = f"https://musicbrainz.org/recording/{rec.get('id')}"
            
            # 태그 수집
            for tag in rec.get("tags", []):
                results["tags"].append(tag.get("name"))
            
            # 앨범 발매 정보 (첫 릴리스 ID는 앨범 아트 조회에 쓴다)
            for rel in rec.get("releases", [])[:3]:
                results["releases"].append(rel.get("title"))
                if not results.get("release_mbid") and rel.get("id"):
                    results["release_mbid"] = rel.get("id")
                if not results["release_date"] and rel.get("date"):
                    results["release_date"] = rel.get("date")

        return results

    def query_wikipedia(self, title: str, artist: str) -> Dict[str, Any]:
        """Wikipedia API를 통해 곡 개요, 인포박스 팩트, 제작/녹음 관련 텍스트 추출"""
        search_q = f"{title} {artist} song"
        search_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(search_q)}&utf8=&format=json"
        
        search_data = self._http_get_json(search_url)
        if not search_data or not search_data.get("query", {}).get("search"):
            return {"found": False, "facts": [], "snippets": []}

        hit = search_data["query"]["search"][0]
        page_title = hit["title"]
        page_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(page_title.replace(' ', '_'))}"

        # 본문 및 발췌본 조회
        content_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&prop=extracts|revisions"
            f"&exintro=1&explaintext=1&rvprop=content&titles={urllib.parse.quote(page_title)}&format=json"
        )
        content_data = self._http_get_json(content_url)
        
        facts = []
        snippets = []

        if content_data and "pages" in content_data.get("query", {}):
            pages = content_data["query"]["pages"]
            pid = list(pages.keys())[0]
            page_info = pages[pid]
            
            # 개요 발췌
            extract = page_info.get("extract", "")
            if extract:
                snippets.append(extract)

            # 위키마크업에서 인포박스(Infobox) 팩트 정규식 파싱
            revisions = page_info.get("revisions", [])
            if revisions:
                raw_wikitext = revisions[0].get("*", "")
                
                # 인포박스 핵심 필드 매핑
                field_patterns = {
                    "Producer": r'\|\s*producer\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Studio": r'\|\s*studio\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Recorded": r'\|\s*recorded\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Released": r'\|\s*released\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Genre": r'\|\s*genre\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Writer": r'\|\s*writer\s*=\s*(.+?)(?=\n\||\n\}\})',
                    "Label": r'\|\s*label\s*=\s*(.+?)(?=\n\||\n\}\})',
                }

                for field, pat in field_patterns.items():
                    m = re.search(pat, raw_wikitext, re.IGNORECASE | re.DOTALL)
                    if m:
                        val = clean_wikitext_value(m.group(1))
                        if val:
                            facts.append({
                                "category": "production" if field in ["Producer", "Studio", "Recorded"] else "meta",
                                "field": field,
                                "value": val,
                                "source_name": "Wikipedia",
                                "source_url": page_url,
                                "is_official": True
                            })

                # 녹음(Recording) / 구성(Music/Composition) 관련 문단 추출
                recording_match = re.search(
                    r'==\s*(?:Writing and recording|Recording|Music and lyrics|Composition|Background and recording)\s*==\s*\n(.*?)(?=\n==)',
                    raw_wikitext, re.DOTALL | re.IGNORECASE
                )
                if recording_match:
                    clean_sec = clean_wikitext_value(recording_match.group(1))
                    if clean_sec:
                        snippets.append(clean_sec[:1500])

        return {
            "found": True,
            "page_title": page_title,
            "page_url": page_url,
            "facts": facts,
            "snippets": snippets
        }

    def collect(self, title: str, artist: str) -> TrackContext:
        """MusicBrainz와 Wikipedia를 통합 조회하여 트랙 컨텍스트 생성"""
        mb_error = wiki_error = None
        try:
            mb = self.query_musicbrainz(title, artist)
        except ExternalServiceError as e:
            mb, mb_error = {"found": False}, e
        try:
            wiki = self.query_wikipedia(title, artist)
        except ExternalServiceError as e:
            wiki, wiki_error = {"found": False}, e

        # 두 외부 서버 모두 연결 실패 -> 네트워크 문제로 판단하고 상위에서 안내
        if mb_error and wiki_error:
            raise ExternalServiceError(f"MusicBrainz: {mb_error} / Wikipedia: {wiki_error}")

        facts: List[CollectedFact] = []
        sources: List[str] = []
        snippets: List[str] = []

        # MusicBrainz Facts
        if mb.get("found"):
            if mb.get("source_url"):
                sources.append(mb["source_url"])
            if mb.get("release_date"):
                facts.append(CollectedFact(
                    category="meta",
                    field="First Release Date",
                    value=mb["release_date"],
                    source_name="MusicBrainz",
                    source_url=mb["source_url"] or "https://musicbrainz.org",
                    is_official=True
                ))
            if mb.get("tags"):
                facts.append(CollectedFact(
                    category="meta",
                    field="Community Tags / Genres",
                    value=", ".join(mb["tags"][:5]),
                    source_name="MusicBrainz",
                    source_url=mb["source_url"] or "https://musicbrainz.org",
                    is_official=False
                ))

        # Wikipedia Facts
        if wiki.get("found"):
            if wiki.get("page_url"):
                sources.append(wiki["page_url"])
            for f in wiki.get("facts", []):
                facts.append(CollectedFact(
                    category=f["category"],
                    field=f["field"],
                    value=f["value"],
                    source_name=f["source_name"],
                    source_url=f["source_url"],
                    is_official=f["is_official"]
                ))
            snippets.extend(wiki.get("snippets", []))

        # 기본 메타데이터 확정
        official_title = mb.get("title") or wiki.get("page_title") or title
        official_artist = mb.get("artist") or artist
        release_date = mb.get("release_date")
        if not release_date:
            for f in facts:
                if f.field in ["Released", "Release Date"]:
                    release_date = f.value
                    break

        genre_set = set()
        for tag in mb.get("tags", []):
            genre_set.add(tag)
        for f in facts:
            if f.field == "Genre":
                for g in f.value.split(","):
                    if g.strip():
                        genre_set.add(g.strip())

        mbid = mb.get("release_mbid") if mb.get("found") else None
        return TrackContext(
            query_title=title,
            query_artist=artist,
            official_title=official_title,
            official_artist=official_artist,
            release_date=release_date,
            genres=list(genre_set)[:6],
            facts=facts,
            article_snippets=snippets,
            sources=list(set(sources)),
            cover_url=f"https://coverartarchive.org/release/{mbid}/front-250" if mbid else None,
        )
