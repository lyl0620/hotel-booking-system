# -*- coding: utf-8 -*-
"""根据分镜与成片时长生成演示视频讲解稿（便于对照视频或自己重录配音）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_video as bv


def mmss(sec):
    return f"{int(sec) // 60:02d}:{int(sec) % 60:02d}"


rows, t = [], 0.0
for i, sc in enumerate(bv.SCENES, 1):
    clip = bv.CLIPS / f"{sc['k']}.mp4"
    dur = bv.media_dur(clip) if clip.exists() else 10.0
    rows.append((i, sc, t, t + dur))
    t += dur

lines = ["# 作品演示视频 讲解稿", "",
         "> 配套视频：`碧海云端酒店系统-作品演示.mp4`，共 %d 个分镜，总时长约 %s。" % (len(rows), mmss(t)),
         "> 讲解词与视频配音一致，可对照节奏自行重录或现场解说。", "",
         "## 分镜目录", "", "| 序号 | 时间 | 内容 |", "|---|---|---|"]
for i, sc, s, e in rows:
    lines.append(f"| {i:02d} | {mmss(s)} – {mmss(e)} | {sc['title']} |")

lines += ["", "---", ""]
for i, sc, s, e in rows:
    lines.append(f"## {i:02d}　{sc['title']}")
    lines.append(f"**时间**：{mmss(s)} – {mmss(e)}（约 {e - s:.0f} 秒）")
    if sc.get("img"):
        lines.append(f"**画面**：系统界面截图 `{sc['img']}`")
    elif sc.get("kind") == "arch":
        lines.append("**画面**：四层技术架构示意图")
    elif sc.get("kind") == "cards":
        lines.append("**画面**：技术栈卡片（%s）" % "、".join(c[0] for c in sc["cards"]))
    elif sc.get("kind") == "stats":
        lines.append("**画面**：测试数据卡片 + 测试说明")
    elif sc.get("kind") in ("bullets",):
        lines.append("**画面**：要点列表")
    elif sc.get("kind") == "title":
        lines.append("**画面**：片头标题页")
    else:
        lines.append("**画面**：片尾页")
    lines.append("")
    lines.append("**讲解词**：")
    lines.append("")
    lines.append("> " + sc["text"])
    lines.append("")

out = bv.ROOT / "docs" / "演示视频讲解稿.md"
out.write_text("\n".join(lines), encoding="utf-8")
print("written", out, "%d 字" % len("".join(lines)))
