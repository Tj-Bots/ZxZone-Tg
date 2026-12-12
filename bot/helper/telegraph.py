"""Telegraph pages (graph.org first, telegra.ph as a fallback), like the Go bot."""
import json
import random
import string

import aiohttp

from bot import LOGGER
from bot.core.config_manager import ZxConfig

APIS = ("https://api.graph.org", "https://api.telegra.ph")
_token = {"value": ""}


async def _call(method, data):
    last = "no response"
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for api in APIS:
            try:
                async with session.post(f"{api}/{method}", data=data) as resp:
                    body = await resp.json(content_type=None)
            except Exception as error:
                last = str(error)
                continue
            if body.get("ok"):
                return body["result"], api
            last = body.get("error", "unknown error")
    raise RuntimeError(f"telegraph {method}: {last}")


async def _get_token():
    if _token["value"]:
        return _token["value"]
    data = {"short_name": "".join(random.choices(string.ascii_letters, k=8))}
    if ZxConfig.AUTHOR_NAME:
        data["author_name"] = ZxConfig.AUTHOR_NAME
    if ZxConfig.AUTHOR_URL:
        data["author_url"] = ZxConfig.AUTHOR_URL
    result, _ = await _call("createAccount", data)
    _token["value"] = result["access_token"]
    LOGGER.info(f"Telegraph Account Generated : {data['short_name']}")
    return _token["value"]


async def create_page(title, nodes):
    """Publish a page. nodes is a list of Telegraph content nodes. Returns the page URL."""
    for attempt in range(2):
        token = await _get_token()
        data = {"access_token": token, "title": title, "content": json.dumps(nodes)}
        if ZxConfig.AUTHOR_NAME:
            data["author_name"] = ZxConfig.AUTHOR_NAME
        if ZxConfig.AUTHOR_URL:
            data["author_url"] = ZxConfig.AUTHOR_URL
        try:
            result, _ = await _call("createPage", data)
            return result.get("url") or f"https://telegra.ph/{result['path']}"
        except RuntimeError:
            if attempt:
                raise
            _token["value"] = ""  # a bad token: make a new account once
    return ""
