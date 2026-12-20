"""Resolve exact prefixes in a TypeR Studio style export without rewriting it."""

from .assets import profile_data


def resolve_styles(profile, prefixes, available_names):
    data = profile_data(profile)
    if not isinstance(data, dict) or not isinstance(data.get("styles"), list):
        raise ValueError("expected a TypeR JSON export with a styles array")
    selected = {}
    for prefix in sorted(prefixes):
        candidates = [
            s
            for s in data["styles"]
            if isinstance(s, dict)
            and isinstance(s.get("prefixes"), list)
            and prefix in s["prefixes"]
        ]
        if len(candidates) != 1:
            raise ValueError(
                f"expected one TypeR style for {prefix}, got {len(candidates)}"
            )
        style = candidates[0]
        try:
            layer = style["textProps"]["layerText"]
            text_ranges = layer["textStyleRange"]
            paragraph_ranges = layer["paragraphStyleRange"]
            font = text_ranges[0]["textStyle"]["fontPostScriptName"]
            size = text_ranges[0]["textStyle"]["size"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"incomplete TypeR text properties for {prefix}") from exc
        if not isinstance(font, str) or font not in available_names:
            raise ValueError(f"missing exact font for {prefix} {font}")
        if type(size) not in (float, int) or not 0 < size < 4096:
            raise ValueError(f"invalid profile font size for {prefix}")
        if (
            len(text_ranges) != 1
            or len(paragraph_ranges) != 1
            or style.get("autoSizeByPageWidth")
        ):
            raise ValueError(
                f"multiple style runs or dynamic width presets require review for {prefix}"
            )
        if style.get("textType", "inherit") not in ("inherit", "paragraph", "box"):
            raise ValueError(f"unsupported text frame type for {prefix}")
        selected[prefix] = style
    return selected
