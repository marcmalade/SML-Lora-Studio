"""Read bounded generation metadata as inert text. Never resolve files or run a graph."""
import json
import zlib

LIMIT = 1024 * 1024


def parse_text(value):
    positive, _, options = value.strip().replace("\r\n", "\n").partition("\nSteps:")
    prompt, sep, negative = positive.partition("Negative prompt:")
    fields = {"prompt": prompt.strip()}
    if sep:
        fields["negative_prompt"] = negative.strip()
    if options:
        fields["settings"] = "Steps:" + options
    return {k: v for k, v in fields.items() if v}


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
    if isinstance(value.get("parameters"), str):
        return [parse_text(value["parameters"])]
    if isinstance(value.get("parameters"), dict):
        value = value["parameters"]
    if not any(isinstance(v, dict) and "class_type" in v for v in value.values()):
        from .civitai import example_generation
        fields = example_generation({"meta": value.get("meta", value.get("metadata", value))})
        if isinstance(value.get("prompt"), str) and value.get("prompt") and "Negative prompt:" in value["prompt"]:
            fields = parse_text(value["prompt"]) | {key: text for key, text in fields.items() if key != "prompt"}
        if isinstance(value.get("settings"), str):
            fields["settings"] = value["settings"]
        return [fields] if fields else []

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
        if node.get("class_type") in ("Reroute", "ConditioningSetArea", "ConditioningSetMask", "ConditioningSetTimestepRange"):
            return prompt(inputs.get("conditioning", inputs.get("")), depth + 1)
        if node.get("class_type") == "ControlNetApplyAdvanced":
            return prompt(inputs.get("negative" if len(link) > 1 and link[1] == 1 else "positive"), depth + 1)
        return ""

    result = []
    for key, node in value.items():
        if not isinstance(node, dict) or node.get("class_type") not in ("KSampler", "KSamplerAdvanced", "SamplerCustom"):
            continue
        inputs = node.get("inputs", {})
        if not isinstance(inputs, dict):
            continue
        settings = {k: v for k, v in inputs.items() if k in (
            "seed", "noise_seed", "steps", "cfg", "sampler_name", "scheduler", "denoise",
            "start_at_step", "end_at_step") and type(v) in (str, int, float, bool)}
        fields = {"prompt": prompt(inputs.get("positive")), "negative_prompt": prompt(inputs.get("negative")),
                  "settings": json.dumps({"sampler_node": key} | settings, ensure_ascii=False, indent=2)}
        if fields["prompt"] or fields["negative_prompt"]:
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
    if not result or len(json.dumps(result, ensure_ascii=False).encode()) > 2 * LIMIT:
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
        if name not in (b"parameters", b"prompt", b"workflow"):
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
            result = [parse_text(text)] if name == b"parameters" else import_json(body)
            if result and result[0]:
                if name == b"workflow":
                    workflow = result
                else:
                    return result
        except (ValueError, IndexError, zlib.error, RecursionError):
            continue
    return workflow
