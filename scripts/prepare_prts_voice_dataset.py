#!/usr/bin/env python3
"""Prepare a local-only PRTS voice dataset manifest and optional audio files.

The generated dataset is intentionally written under data/prts_voice/, which is
ignored by this repository. Use only for local research experiments.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

import requests


API_URL = "https://prts.wiki/api.php"
AUDIO_ROOT = "https://torappu.prts.wiki/assets/audio"
VOICE_CATEGORY = "分类:有官方日文文本的干员语音"
USER_AGENT = "VoiceWeaver data prep (local research; github.com/LLLLLUOTJ/VoiceWeaver)"


@dataclass
class VoiceItem:
    title: str
    index: str
    filename: str
    cond: str
    place_type: str
    direct_links: dict[str, str]
    detail: dict[str, str]


class VoiceDataParser(HTMLParser):
    """Extract the static voice table data rendered into page HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root: dict[str, str] | None = None
        self.items: list[VoiceItem] = []
        self._item_attrs: dict[str, str] | None = None
        self._detail_kind: str | None = None
        self._detail_chunks: list[str] = []
        self._detail: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_d = {k: v or "" for k, v in attrs}
        if tag == "div" and attrs_d.get("id") == "voice-data-root":
            self.root = attrs_d
            return
        classes = set(attrs_d.get("class", "").split())
        if tag == "div" and "voice-data-item" in classes:
            self._item_attrs = attrs_d
            self._detail = {}
            return
        if self._item_attrs is not None and tag == "div" and "voice-item-detail" in classes:
            self._detail_kind = attrs_d.get("data-kind-name", "")
            self._detail_chunks = []

    def handle_data(self, data: str) -> None:
        if self._detail_kind is not None:
            self._detail_chunks.append(data)

    def handle_entityref(self, name: str) -> None:
        if self._detail_kind is not None:
            self._detail_chunks.append(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self._detail_kind is not None:
            self._detail_chunks.append(html.unescape(f"&#{name};"))

    def handle_endtag(self, tag: str) -> None:
        if tag != "div":
            return
        if self._detail_kind is not None:
            text = html.unescape("".join(self._detail_chunks)).strip()
            self._detail[self._detail_kind] = re.sub(r"\s+", " ", text)
            self._detail_kind = None
            self._detail_chunks = []
            return
        if self._item_attrs is not None:
            direct_links = parse_mapping(self._item_attrs.get("data-direct-links", ""))
            self.items.append(
                VoiceItem(
                    title=self._item_attrs.get("data-title", ""),
                    index=self._item_attrs.get("data-voice-index", ""),
                    filename=self._item_attrs.get("data-voice-filename", "").lower(),
                    cond=self._item_attrs.get("data-cond", ""),
                    place_type=self._item_attrs.get("data-place-type", ""),
                    direct_links=direct_links,
                    detail=dict(self._detail),
                )
            )
            self._item_attrs = None
            self._detail = {}


def parse_mapping(value: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in filter(None, value.split(",")):
        if ":" in part:
            key, val = part.split(":", 1)
            out[key] = val
    return out


def request_json(session: requests.Session, params: dict[str, str | int]) -> dict:
    response = session.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def iter_category_pages(session: requests.Session, limit: int | None) -> Iterable[str]:
    fetched = 0
    cont: str | None = None
    while True:
        params: dict[str, str | int] = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": VOICE_CATEGORY,
            "cmlimit": "max",
            "format": "json",
        }
        if cont:
            params["cmcontinue"] = cont
        data = request_json(session, params)
        for item in data.get("query", {}).get("categorymembers", []):
            title = item.get("title")
            if not title:
                continue
            yield title
            fetched += 1
            if limit is not None and fetched >= limit:
                return
        cont = data.get("continue", {}).get("cmcontinue")
        if not cont:
            return


def fetch_page_html(session: requests.Session, title: str) -> tuple[str, int | None]:
    data = request_json(
        session,
        {
            "action": "parse",
            "page": title,
            "prop": "text|revid",
            "format": "json",
        },
    )
    parsed = data["parse"]
    return parsed["text"]["*"], parsed.get("revid")


def audio_url(base_path: str, filename: str, audio_format: str) -> str:
    suffix = f".{audio_format.lstrip('.')}"
    file_part = re.sub(r"\.[^.]+$", suffix, filename)
    return f"{AUDIO_ROOT}/{base_path}/{quote(file_part)}"


def safe_name(value: str) -> str:
    value = value.replace("/", "_").replace("\\", "_")
    value = re.sub(r"\s+", "_", value)
    return re.sub(r"[^0-9A-Za-z._\-\u4e00-\u9fffぁ-んァ-ン一-龥]+", "_", value).strip("_")


def lang_allowed(lang: str, filters: list[str] | None) -> bool:
    if not filters:
        return True
    return any(f == lang for f in filters)


def resolve_base_path(lang: str, voice_base: dict[str, str]) -> tuple[str, str] | tuple[None, None]:
    if lang in voice_base:
        return lang, voice_base[lang]
    aliases = {
        "中文": ("中文", "汉语", "普通话"),
        "繁体中文": ("中文", "繁体", "普通话"),
        "日文": ("日文", "日语", "日本語"),
        "英文": ("英文", "英语", "English"),
        "韩文": ("韩文", "韩语", "한국어"),
    }
    probes = aliases.get(lang, (lang,))
    for key, path in voice_base.items():
        if any(probe and probe in key for probe in probes):
            return key, path
    return None, None


def download_file(session: requests.Session, url: str, path: Path, sleep_s: float) -> bool:
    if path.exists() and path.stat().st_size > 0:
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    with session.get(url, stream=True, timeout=60) as response:
        if response.status_code == 404:
            return False
        response.raise_for_status()
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
        tmp.replace(path)
    if sleep_s > 0:
        time.sleep(sleep_s)
    return True


def build_records(args: argparse.Namespace) -> list[dict]:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    records: list[dict] = []
    titles = list(iter_category_pages(session, args.max_pages))
    for page_i, title in enumerate(titles, start=1):
        print(f"[{page_i}/{len(titles)}] {title}", file=sys.stderr)
        page_html, revid = fetch_page_html(session, title)
        parser = VoiceDataParser()
        parser.feed(page_html)
        if not parser.root:
            print(f"  skip: no voice-data-root", file=sys.stderr)
            continue
        voice_key = parser.root.get("data-voice-key", "")
        voice_base = parse_mapping(parser.root.get("data-voice-base", ""))
        character = title.rsplit("/", 1)[0]
        for item in parser.items:
            for lang, text in item.detail.items():
                if not lang_allowed(lang, args.lang):
                    continue
                audio_variant, base_path = resolve_base_path(lang, voice_base)
                if not base_path:
                    continue
                url = item.direct_links.get(lang) or audio_url(base_path, item.filename, args.audio_format)
                ext = Path(url.split("?", 1)[0]).suffix or f".{args.audio_format}"
                rel_audio = Path("audio") / safe_name(character) / lang / f"{safe_name(item.index + '_' + item.title)}{ext}"
                record = {
                    "id": f"{safe_name(character)}_{item.index}_{lang}",
                    "character": character,
                    "page_title": title,
                    "page_url": f"https://prts.wiki/w/{quote(title)}",
                    "revision_id": revid,
                    "voice_key": voice_key,
                    "voice_title": item.title,
                    "voice_index": item.index,
                    "language": lang,
                    "audio_variant": audio_variant,
                    "text": text,
                    "condition": item.cond,
                    "place_type": item.place_type,
                    "source_audio_url": url,
                    "audio_path": str(rel_audio),
                }
                if args.download:
                    ok = download_file(session, url, args.output_dir / rel_audio, args.sleep)
                    record["downloaded"] = ok
                records.append(record)
        if args.sleep > 0:
            time.sleep(args.sleep)
    return records


def write_outputs(records: list[dict], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = output_dir / "manifest.jsonl"
    with manifest.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    fields = [
        "id",
        "character",
        "voice_title",
        "language",
        "text",
        "audio_path",
        "source_audio_url",
        "page_url",
        "revision_id",
    ]
    with (output_dir / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({key: record.get(key, "") for key in fields})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("data/prts_voice"))
    parser.add_argument("--max-pages", type=int, default=3, help="default small smoke run; use 0 for all")
    parser.add_argument("--lang", action="append", help="repeatable, e.g. --lang 中文 --lang 日文")
    parser.add_argument("--audio-format", choices=["mp3", "wav"], default="mp3")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--sleep", type=float, default=0.2)
    args = parser.parse_args()
    if args.max_pages == 0:
        args.max_pages = None
    records = build_records(args)
    write_outputs(records, args.output_dir)
    print(f"wrote {len(records)} records to {args.output_dir}")


if __name__ == "__main__":
    main()
