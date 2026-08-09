"""itn.py — 轻量中文 ITN（逆文本规范化）
把语音识别的「说的形式」转回「写的形式」：
  一万两千八百 → 12800      三点二十五分 → 3点25分     二块五 → 2块5
  二零二四 → 2024           二点五 → 2.5               百分之七十 → 70%
  艾特 → @                  gmail点com → gmail.com     g p t四 → gpt4
安全护栏：散文中的数字保持汉字（三个动作 / 一句话 / 一些 不会被误转）。
"""
import re

DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "幺": 1}
UNITS = {"十": 10, "百": 100, "千": 1000}
BIG_UNITS = {"万": 10000, "亿": 100000000}
NUM_CHARS = set(DIGITS) | set(UNITS) | set(BIG_UNITS)

# 单个数字字在这些「强数字语境」前才允许转换（防止 三个→3个 这种误转）
STRONG_NEXT = set("块毛角分点号日年月岁层楼倍成折米")
# 邮箱/网址后缀
TLD = ("com", "net", "cn", "org", "io", "dev", "app", "me", "edu", "gov", "cc", "top", "vip")


def _parse_cardinal(s: str) -> int:
    """一万两千八百 → 12800；二十 → 20；两千万 → 20000000"""
    total, section, num = 0, 0, None
    for ch in s:
        if ch in DIGITS:
            num = DIGITS[ch]
        elif ch in UNITS:
            section += (num if num is not None else 1) * UNITS[ch]
            num = None
        elif ch in BIG_UNITS:
            section += num or 0
            total += section * BIG_UNITS[ch]
            section, num = 0, None
    return total + section + (num or 0)


def _format_cardinal(run: str, value: int) -> str:
    """大数按中文读写习惯保留 万/亿：一百万 → 100万；一万两千八百 → 12800"""
    if value >= 100000000 and value % 100000000 == 0 and "亿" in run:
        return f"{value // 100000000}亿"
    if value >= 10000 and value % 10000 == 0 and "万" in run:
        return f"{value // 10000}万"
    return str(value)


def _has_unit(run: str) -> bool:
    return any(c in UNITS or c in BIG_UNITS for c in run)


def _is_latin(ch: str) -> bool:
    return bool(ch) and ch.isascii() and ch.isalpha()


def _num_value(run: str) -> str:
    """数字词 → 阿拉伯值字符串（供 百分之 等预正则使用）"""
    if _has_unit(run):
        return _format_cardinal(run, _parse_cardinal(run))
    if len(run) == 1:
        return str(DIGITS[run])
    return "".join(str(DIGITS[c]) for c in run)


def _convert_run(run: str, prev: str, nxt: str) -> str:
    """转换一个纯数字词 run（不含 点）。"""
    if _has_unit(run):
        return _format_cardinal(run, _parse_cardinal(run))
    # 纯数字字
    if len(run) >= 2:
        return "".join(str(DIGITS[c]) for c in run)   # 二零二四 → 2024；一五 → 15
    # 单字：仅强语境转换
    if nxt in STRONG_NEXT or prev == "块" or _is_latin(prev) or _is_latin(nxt):
        return str(DIGITS[run])
    return run                                       # 三个 / 一句话 / 一些 → 保持


def _collapse_spaced_letters(text: str) -> str:
    """g p t → gpt；i o s → ios（只合并「被空格分隔的连续单字母」整段，不伤 I am 等正常文本；
    注意 Python re 的 \\b 把汉字也算单词字符，不能用 \\b 判断边界）"""
    pat = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z] )+[A-Za-z](?![A-Za-z0-9])")
    return pat.sub(lambda m: m.group(0).replace(" ", ""), text)


def apply_itn(text: str) -> str:
    if not text:
        return text
    t = text.replace("艾特", "@")
    t = _collapse_spaced_letters(t)

    # ── 百分之N → N%（先于主扫描，防止「百」被当数字吃掉）──
    num_pat = "[零一二三四五六七八九十百千万亿两幺]+"
    t = re.sub(r"百分之(" + num_pat + r")",
               lambda m: _num_value(m.group(1)) + "%", t)

    # ── 邮箱/网址：字母之间的「点」→ . ──
    t = re.sub(r"(?<=[A-Za-z0-9])点(?=(?:" + "|".join(TLD) + r")\b)", ".", t)

    # ── 主扫描：数字词识别与转换 ──
    out = []
    i, n = 0, len(t)
    while i < n:
        ch = t[i]
        if ch in NUM_CHARS:
            j = i
            while j < n and t[j] in NUM_CHARS:
                j += 1
            run = t[i:j]
            prev = t[i - 1] if i > 0 else ""
            nxt = t[j] if j < n else ""

            # 点 号相关：时间 / 小数
            if nxt == "点":
                # 看 点 后面的内容判断时间还是小数
                k = j + 1
                m = k
                while m < n and t[m] in NUM_CHARS:
                    m += 1
                after = t[k:m]
                after_next = t[m] if m < n else ""
                if after == "半" or (after and _has_unit(after)) or after_next == "分":
                    # 时间：三点二十五分 → 3点25分；三点半 → 3点半
                    if len(run) == 1:
                        out.append(str(DIGITS[run]))
                    else:
                        out.append(_convert_run(run, prev, nxt))
                    out.append("点")
                    i = j + 1          # 跳过 点，后续数字走主循环（二十五→25）
                    continue
                elif after and not _has_unit(after) and len(run) == 1 and len(after) <= 2:
                    # 小数：二点五 → 2.5；三点一四 → 3.14
                    frac = "".join(str(DIGITS[c]) for c in after)
                    out.append(f"{DIGITS[run]}.{frac}")
                    i = m
                    continue

            out.append(_convert_run(run, prev, nxt))
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


if __name__ == "__main__":
    cases = [
        # (输入, 期望)
        ("明天下午三点二十五分，我们用zoom开产品会", "明天下午3点25分，我们用zoom开产品会"),
        ("记得带上iphone一五和那个花了一万两千八百块钱买的麦克风", "记得带上iphone15和那个花了12800块钱买的麦克风"),
        ("这个api的价格是每一百万token二块五", "这个api的价格是每100万token2块5"),
        ("比g p t四便宜了大概百分之七十", "比gpt4便宜了大概70%"),
        ("我的微信号是zhangsan二零二四", "我的微信号是zhangsan2024"),
        ("邮箱是test幺二三艾特gmail点com", "邮箱是test123@gmail.com"),
        ("三点半叫我", "3点半叫我"),
        ("他身高一米八三", "他身高1米83"),
        ("今年二零二五年", "今年2025年"),
        ("价格是二点五美元", "价格是2.5美元"),
        # ── 安全护栏：必须保持不变 ──
        ("三个动作都有证据", "三个动作都有证据"),
        ("一句话说清楚", "一句话说清楚"),
        ("我想一下明天早上九点见", "我想一下明天早上9点见"),
        ("百分之五十的把握", "50%的把握"),
        ("我有一些想法", "我有一些想法"),
        ("去过两次上海", "去过两次上海"),
    ]
    fails = 0
    for src, want in cases:
        got = apply_itn(src)
        ok = got == want
        fails += not ok
        print(("✅" if ok else "❌"), src, "→", got, "" if ok else f"(期望: {want})")
    print(f"\n{len(cases)-fails}/{len(cases)} passed")
