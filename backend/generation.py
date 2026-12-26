"""Read bounded generation metadata as inert text. Never resolve files or run a graph."""
import json
import math
import re
import zlib

LIMIT = 1024 * 1024


def settings_object(text):
    if not text.startswith("Steps:"):
        return object_value(text)
    names = {"Steps": "steps", "Sampler": "sampler", "Schedule type": "scheduler",
             "CFG scale": "cfgScale", "Seed": "seed", "Denoising strength": "denoise"}
    result = {}
    for part in re.split(r",\s*(?=[\w .-]{1,48}: )", text):
        key, _, value = part.partition(": ")
        if value:
            result[names.get(key, key)] = value
    return result


def merge_generation(saved, incoming):
    result = saved | incoming
    if "settings" in saved and "settings" in incoming and saved["settings"] != incoming["settings"]:
        try:
            a, b = settings_object(saved["settings"]), settings_object(incoming["settings"])
            if a or b:
                # A1111 text carries sampler and CFG even when the API only returned a seed.
                a = a or {"parameters": saved["settings"]}
                b = b or {"parameters": incoming["settings"]}
                combined = json.dumps(a | b, ensure_ascii=False, indent=2, allow_nan=False)
                if len(combined) <= 262144:
                    result["settings"] = combined
        except (ValueError, RecursionError):
            pass
    return result


def parse_text(value):
    text = value.strip().replace("\r\n", "\n")
    split = re.search(r"(?im)^[ \t]*Steps:\s*(?=\d)", text)
    positive, options = (text[:split.start()], text[split.end():]) if split else (text, "")
    prompt, sep, negative = positive.partition("Negative prompt:")
    fields = {"prompt": prompt.strip()}
    if sep:
        fields["negative_prompt"] = negative.strip()
    if options:
        fields["settings"] = "Steps: " + options
    return {k: v for k, v in fields.items() if v}


def object_value(value):
    if isinstance(value, str) and len(value) <= LIMIT and value.lstrip().startswith("{"):
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return {}
    return value if isinstance(value, dict) else {}


def example_generation(item):
    """Civitai returns both meta={...} and meta={id, meta={...}} for the same image."""
    meta = object_value(item.get("meta"))
    if not meta:
        meta = object_value(item.get("metadata"))
        if not (set(meta) - {"size", "width", "height", "hash", "nsfwLevelReason"}):
            return {}
    if "meta" in meta:
        if item.get("id") and meta.get("id") and str(meta["id"]) != str(item["id"]):
            return {}
        meta = object_value(meta.get("meta"))
    if not meta:
        return {}
    raw = meta.get("parameters")
    parameters = object_value(raw)
    result = parse_text(raw) if not parameters and isinstance(raw, str) and len(raw) <= 262144 else {}
    meta = parameters | object_value(meta.get("settings")) | meta
    aliases = {"prompt": ("prompt", "positivePrompt", "positive_prompt", "Prompt", "positive", "Positive prompt"),
               "negative_prompt": ("negativePrompt", "negative_prompt", "Negative prompt", "negative", "Negative Prompt")}
    for key, names in aliases.items():
        value = next((meta[name] for name in names if isinstance(meta.get(name), str) and meta[name].strip()), "")
        if value:
            if key == "prompt":
                result.update(parse_text(value[:262144]))
            else:
                result[key] = value[:262144]
    names = ("seed", "sampler", "steps", "cfgScale", "Model", "Size", "Clip skip", "Schedule type",
             "sampler_name", "scheduler", "cfg", "cfg_scale", "clipSkip", "width", "height", "model",
             "denoise", "denoisingStrength", "fps", "frameRate", "duration", "frames", "numFrames",
             "motionBucketId", "guidance", "aspectRatio", "modelVersionId", "samplerName", "noise_seed",
             "Seed", "Sampler", "Scheduler", "Steps", "CFG", "CFG scale", "Denoising strength")
    settings = {name: meta[name] for name in names if type(meta.get(name)) in (int, bool) or
                (isinstance(meta.get(name), str) and meta[name].strip() and len(meta[name]) <= 4096) or
                (type(meta.get(name)) is float and -1e20 <= meta[name] <= 1e20)}
    for field in ("resources", "civitaiResources", "additionalNetworks", "additionalResources"):
        resources = meta.get(field, item.get(field))
        if isinstance(resources, list) and resources:
            parts = [{k: v for k, v in resource.items() if k in (
                "name", "id", "modelVersionId", "type", "weight", "strength", "hash", "modelName")
                and type(v) in (str, int, float, bool) and len(str(v)) <= 500
                and (type(v) is not float or math.isfinite(v))}
                for resource in resources[:64] if isinstance(resource, dict)]
            if any(parts):
                settings[field] = [part for part in parts if part]
    if settings:
        encoded = json.dumps(settings, ensure_ascii=False, indent=2, allow_nan=False)
        if len(encoded) <= 262144:
            result = merge_generation({"settings": encoded}, result)
    elif isinstance(meta.get("settings"), str) and 0 < len(meta["settings"]) <= 262144:
        result["settings"] = meta["settings"]
    # Do not infer the final sampler from a graph with multiple branches.
    if not result.get("prompt") or not ({"sampler", "sampler_name"} & settings.keys() and "scheduler" in settings):
        for name in ("comfy", "workflow", "prompt"):
            if name == "prompt" and isinstance(meta.get(name), str):
                continue
            graph = object_value(meta.get(name))
            if not graph:
                continue
            try:
                if isinstance(graph.get("prompt"), dict):
                    graph = graph["prompt"]
                if "nodes" in graph and "links" in graph:
                    graph = workflow_graph(graph)
                variants = graph_candidates(graph)
                if len(variants) == 1:
                    result = merge_generation(variants[0], result)
                    break
            except (TypeError, ValueError, RecursionError, KeyError):
                continue
    return {k: v for k, v in result.items() if v and len(v) <= 262144}


def workflow_graph(workflow):
    # ComfyUI's UI export stores socket references separately from node parameters.
    links = {}
    raw_links = workflow.get("links")
    if not isinstance(raw_links, list) or len(raw_links) > 16384:
        raise ValueError("Invalid workflow links.")
    for edge in raw_links:
        if isinstance(edge, list) and len(edge) >= 5:
            links[str(edge[0])] = [edge[1], edge[2]]
        elif isinstance(edge, dict) and "origin_id" in edge:
            links[str(edge["id"])] = [edge["origin_id"], edge.get("origin_slot", 0)]
    graph = {}
    nodes = workflow.get("nodes")
    if not isinstance(nodes, list) or len(nodes) > 4096:
        raise ValueError("Invalid workflow nodes.")
    for node in nodes:
        if not isinstance(node, dict) or node.get("mode") in (2, 4):
            continue
        name = str(node.get("id"))
        if name in graph:
            raise ValueError("Duplicate workflow node.")
        kind = node.get("type")
        inputs = {socket["name"]: links.get(str(socket["link"])) for socket in node.get("inputs") or []
                  if isinstance(socket, dict) and isinstance(socket.get("name"), str) and socket.get("link") is not None}
        values = node.get("widgets_values")
        if isinstance(values, list) and values:
            if kind == "CLIPTextEncode" and not inputs.get("text") and isinstance(values[0], str):
                inputs["text"] = values[0]
            elif kind == "KSampler" and len(values) >= 7:
                for key, index in (("seed", 0), ("steps", 2), ("cfg", 3), ("sampler_name", 4), ("scheduler", 5), ("denoise", 6)):
                    inputs.setdefault(key, values[index])
        graph[name] = {"class_type": kind, "inputs": inputs}
    return graph


def candidates(value):
    if not isinstance(value, dict) or len(value) > 4096:
        return []
    if isinstance(value.get("prompt"), dict):
        value = value["prompt"]
    elif isinstance(value.get("workflow"), dict):
        value = value["workflow"]
    if isinstance(value.get("nodes"), list) and "links" in value:
        value = workflow_graph(value)
    if isinstance(value.get("parameters"), str) and not object_value(value["parameters"]):
        return [parse_text(value["parameters"])]
    if isinstance(value.get("parameters"), dict):
        value = value["parameters"]
    if not any(isinstance(v, dict) and "class_type" in v for v in value.values()):
        fields = example_generation(value if "meta" in value or "metadata" in value else {"meta": value})
        return [fields] if fields else []

    return graph_candidates(value)


def graph_candidates(value):
    if not isinstance(value, dict) or len(value) > 4096:
        return []

    def prompt(link, depth=0):
        if depth > 16 or not isinstance(link, list) or not link:
            return ""
        node = value.get(str(link[0]), {})
        inputs = node.get("inputs", {}) if isinstance(node, dict) else {}
        if not isinstance(inputs, dict):
            return ""
        if node.get("class_type") in ("CLIPTextEncode", "CLIPTextEncodeSDXL", "CLIPTextEncodeFlux"):
            for name in ("text", "text_g", "clip_l", "t5xxl"):
                if isinstance(inputs.get(name), str):
                    return inputs[name]
        if node.get("class_type") in ("Reroute", "ConditioningSetArea", "ConditioningSetMask",
                                      "ConditioningSetTimestepRange", "FluxGuidance"):
            return prompt(inputs.get("conditioning", inputs.get("")), depth + 1)
        if node.get("class_type") == "ControlNetApplyAdvanced":
            return prompt(inputs.get("negative" if len(link) > 1 and link[1] == 1 else "positive"), depth + 1)
        return ""

    result = []
    for key, node in value.items():
        if not isinstance(node, dict) or node.get("class_type") not in (
                "KSampler", "KSamplerAdvanced", "SamplerCustom", "SamplerCustomAdvanced"):
            continue
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        inputs = dict(inputs)
        for socket, kinds in (("sampler", ("KSamplerSelect",)), ("sigmas", ("BasicScheduler",)),
                              ("noise", ("RandomNoise",)), ("guider", ("BasicGuider", "CFGGuider"))):
            ref = inputs.get(socket)
            linked = value.get(str(ref[0])) if isinstance(ref, list) and ref else None
            if isinstance(linked, dict) and linked.get("class_type") in kinds and isinstance(linked.get("inputs"), dict):
                inputs.update(linked["inputs"])
        if "conditioning" in inputs:
            inputs.setdefault("positive", inputs["conditioning"])
        settings = {k: v for k, v in inputs.items() if k in (
            "seed", "noise_seed", "steps", "cfg", "sampler_name", "scheduler", "denoise",
            "start_at_step", "end_at_step") and type(v) in (str, int, float, bool)
            and (type(v) is not float or math.isfinite(v))}
        fields = {"prompt": prompt(inputs.get("positive")), "negative_prompt": prompt(inputs.get("negative")),
                  "settings": json.dumps({"sampler_node": key} | settings, ensure_ascii=False, indent=2)}
        if fields["prompt"] or fields["negative_prompt"] or settings:
            result.append({k: v for k, v in fields.items() if v})
        if len(result) >= 16:
            break
    return result


def import_json(raw):
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("JSON must be 1 MiB or smaller.")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
        result = candidates(data)
    except (ValueError, KeyError, TypeError, RecursionError, UnicodeError) as error:
        raise ValueError("Invalid UTF-8 generation JSON.") from error
    if (not result or not all(result) or len(json.dumps(result, ensure_ascii=False).encode()) > 2 * LIMIT
            or any(len(value) > 262144 for item in result for value in item.values())):
        raise ValueError("No supported prompt or generation settings found within the import limits.")
    return result


def png_candidates(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return []
    offset, remaining = 8, LIMIT
    workflow = []
    for _ in range(4096):
        size = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        start, end = offset + 8, offset + 8 + size
        if end + 4 > len(data) or kind == b"IEND":
            break
        offset = end + 4
        if kind not in (b"tEXt", b"zTXt", b"iTXt") or size > remaining:
            continue
        if zlib.crc32(data[start - 4:end]) != int.from_bytes(data[end:end + 4], "big"):
            continue
        name, _, body = data[start:end].partition(b"\0")
        name = name.lower()
        if name not in (b"parameters", b"prompt", b"workflow", b"comment", b"metadata"):
            continue
        try:
            compressed = kind == b"zTXt"
            if kind == b"iTXt":
                compressed = body[0] == 1
                body = body[2:].split(b"\0", 2)[2]
            elif compressed:
                body = body[1:]
            if compressed:
                decoder = zlib.decompressobj()
                body = decoder.decompress(body, remaining + 1)
                if not decoder.eof or decoder.unused_data:
                    break
            remaining -= len(body)
            if remaining < 0:
                break
            text = body.decode("utf-8-sig", errors="replace")
            if text.lstrip().startswith("{"):
                result = import_json(body)
            elif name in (b"parameters", b"prompt") or "Steps:" in text:
                result = [parse_text(text)]
            else:
                continue
            if result and result[0]:
                if name == b"workflow":
                    workflow = result
                else:
                    return result
        except (ValueError, IndexError, zlib.error, RecursionError):
            continue
    return workflow


def exif_blocks(data):
    """Scan container headers only, without invoking an image or TIFF decoder."""
    if data.startswith(b"\xff\xd8"):
        pos = 2
        for _ in range(1024):
            if pos + 4 > len(data) or data[pos] != 255 or data[pos + 1] in (0xDA, 0xD9):
                break
            length = int.from_bytes(data[pos + 2:pos + 4], "big")
            end = pos + 2 + length
            if length < 2 or end > len(data):
                break
            if data[pos + 1] == 0xE1 and data[pos + 4:pos + 10] == b"Exif\0\0":
                yield data[pos + 10:end]
            pos = end
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        pos = 12
        for _ in range(4096):
            if pos + 8 > len(data):
                break
            length = int.from_bytes(data[pos + 4:pos + 8], "little")
            end = pos + 8 + length
            if end > len(data):
                break
            if data[pos:pos + 4] == b"EXIF" and length <= LIMIT:
                yield data[pos + 8:end].removeprefix(b"Exif\0\0")
            pos = end + length % 2


def exif_text(block):
    if block[:4] not in (b"II*\0", b"MM\0*"):
        return
    order = "little" if block[:2] == b"II" else "big"

    def number(pos, size=4):
        return int.from_bytes(block[pos:pos + size], order)

    offset = number(4)
    remaining = LIMIT
    for _ in range(2):  # IFD0, then the Exif subdirectory
        count = number(offset, 2)
        if not offset or count > 512 or offset + 2 + 12 * count > len(block):
            break
        sub = 0
        for pos in range(offset + 2, offset + 2 + 12 * count, 12):
            tag = number(pos, 2)
            if tag == 34665:
                sub = number(pos + 8)
                continue
            # ImageDescription, UserComment, XPComment, Make and Model (ComfyUI WebP).
            if tag not in (270, 37510, 40092, 271, 272) or number(pos + 2, 2) not in (1, 2, 7):
                continue
            size = number(pos + 4)
            start = number(pos + 8) if size > 4 else pos + 8
            if not 0 < size <= remaining or start + size > len(block):
                continue
            remaining -= size
            raw = block[start:start + size]
            if raw.startswith(b"UNICODE\0") or tag == 40092:
                raw = raw.removeprefix(b"UNICODE\0")
                codec = "utf-16-le" if tag == 40092 or raw[1:2] == b"\0" else "utf-16-be"
                if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
                    codec = "utf-16"
            else:
                raw = raw.removeprefix(b"ASCII\0\0\0").removeprefix(bytes(8))
                codec = "utf-8-sig"
            yield raw.decode(codec, errors="replace").strip("\0 ")
        offset = sub


def image_candidates(data):
    """Only generation signatures count, never generic camera descriptions."""
    try:
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            result = png_candidates(data)
        else:
            result = []
            remaining = LIMIT
            for block in exif_blocks(data):
                remaining -= len(block)
                if remaining < 0:
                    break
                for text in exif_text(block):
                    value = re.sub(r"^(?:prompt|workflow|parameters):\s*", "", text, flags=re.IGNORECASE)
                    if value.startswith("{"):
                        fields = candidates(object_value(value))
                    elif "Steps:" in value or "Negative prompt:" in value:
                        fields = [parse_text(value)]
                    else:
                        continue
                    if fields and fields[0]:
                        result = fields
                        if not text.lower().startswith("workflow:"):
                            break
                if result:
                    break
        if (len(json.dumps(result, ensure_ascii=False).encode()) <= 2 * LIMIT
                and all(len(v) <= 262144 for item in result for v in item.values())):
            return result
    except (ValueError, KeyError, TypeError, RecursionError, IndexError):
        pass
    return []
