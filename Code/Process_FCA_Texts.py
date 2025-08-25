import os
import re
import json
import hashlib

# === 配置 ===
input_dir = "FCA_Handbook_By_Section_Modified"
output_dir = "FCA_Handbook_Cleaned_Modified"
os.makedirs(output_dir, exist_ok=True)

MIN_CHARS = 400  # 最小长度，低于则与下一条合并
MAX_CHARS = 600  # 最大长度，超过则拆分

# 匹配法规编号（如 1.1, 2.3A, 7.4.2B）
paragraph_pattern = re.compile(r'^\s*(\d+(?:\.\d+)*[A-Z]?)\s+(.*)$')

# 在长段落内部按句号或分号+大写字母切分
split_symbols = re.compile(r'(?<=[.;])\s+(?=[A-Z])')

# 计算唯一哈希，避免重复
def compute_hash(section, title, content):
    return hashlib.md5(f"{section}|{title}|{content}".encode("utf-8")).hexdigest()

def merge_short_blocks(blocks):
    """合并短段落"""
    merged = []
    buf = None
    for blk in blocks:
        if buf is None:
            buf = blk
        else:
            if len(buf["text"]) < MIN_CHARS:
                # 合并到上一条
                buf["text"] += " " + blk["text"]
                if buf["paragraph_id"] != blk["paragraph_id"]:
                    buf["paragraph_id"] += f"–{blk['paragraph_id']}"
            else:
                merged.append(buf)
                buf = blk
    if buf:
        merged.append(buf)
    return merged

def split_long_blocks(blocks):
    """拆分长段落"""
    new_blocks = []
    for blk in blocks:
        if len(blk["text"]) > MAX_CHARS:
            subs = re.split(split_symbols, blk["text"])
            cur_text = ""
            part_idx = 1
            for sub in subs:
                if len(cur_text) + len(sub) + 1 > MAX_CHARS and cur_text:
                    new_blk = blk.copy()
                    new_blk["paragraph_id"] = f"{blk['paragraph_id']}_part{part_idx}"
                    new_blk["text"] = cur_text.strip()
                    new_blocks.append(new_blk)
                    part_idx += 1
                    cur_text = sub
                else:
                    cur_text += " " + sub
            if cur_text.strip():
                new_blk = blk.copy()
                new_blk["paragraph_id"] = f"{blk['paragraph_id']}_part{part_idx}"
                new_blk["text"] = cur_text.strip()
                new_blocks.append(new_blk)
        else:
            new_blocks.append(blk)
    return new_blocks

# 遍历文件
for filename in os.listdir(input_dir):
    if not filename.endswith(".txt"):
        continue

    section = filename.replace(".txt", "")
    filepath = os.path.join(input_dir, filename)

    with open(filepath, "r", encoding="utf-8") as f:
        raw_text = f.read()

    # 按“=线”分段（标题 + 内容）
    parts = [p.strip() for p in raw_text.split("=" * 80) if p.strip()]
    blocks = []
    seen_hashes = set()

    for i in range(0, len(parts) - 1, 2):
        raw_title = parts[i]
        title = re.sub(r'\s+', ' ', raw_title).strip()
        body = parts[i + 1]

        lines = body.splitlines()
        for j, line in enumerate(lines):
            line = line.strip()
            if not line or len(line) < 5:
                continue

            paragraph_id = None
            content = line

            match = paragraph_pattern.match(line)
            if match:
                paragraph_id = match.group(1)
                content = match.group(2).strip()

            para_hash = compute_hash(section, title, content)
            if para_hash in seen_hashes:
                continue
            seen_hashes.add(para_hash)

            blocks.append({
                "section": section,
                "title": title,
                "paragraph_id": paragraph_id or f"{section}-{i}-{j}",
                "text": content
            })

    # 先合并短的，再拆分长的
    merged_blocks = merge_short_blocks(blocks)
    final_blocks = split_long_blocks(merged_blocks)

    # 输出 JSON
    output_path = os.path.join(output_dir, section + ".json")
    with open(output_path, "w", encoding="utf-8") as f_out:
        json.dump(final_blocks, f_out, ensure_ascii=False, indent=2)

    print(f"✅ {section}: {len(final_blocks)} clean paragraphs → {output_path}")
