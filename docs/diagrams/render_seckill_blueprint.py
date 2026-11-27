#!/usr/bin/env python3
"""Generate the single-image 6-stage Seckill & Multi-Level Cache full-flow SVG blueprint."""
from __future__ import annotations

import html
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
SVG_PATH = OUT_DIR / "seckill-full-flow.svg"

W, H = 2640, 2240
FONT = "'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'Noto Sans CJK SC', -apple-system, BlinkMacSystemFont, sans-serif"

STYLES = {
    "norm":   ("#ffffff", "#64748b", "#0f172a"),
    "ok":     ("#ecfdf5", "#10b981", "#065f46"),
    "err":    ("#fff1f2", "#f43f5e", "#881337"),
    "warn":   ("#fffbeb", "#f59e0b", "#78350f"),
    "mq":     ("#f5f3ff", "#8b5cf6", "#4c1d95"),
    "redis":  ("#fef2f2", "#ef4444", "#7f1d1d"),
    "mysql":  ("#eff6ff", "#3b82f6", "#1e3a8a"),
    "cond":   ("#fefce8", "#eab308", "#713f12"),
}


class SvgBuilder:
    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.panels: list[str] = []
        self.edges: list[str] = []
        self.nodes: list[str] = []
        self.overlays: list[str] = []
        self.boxes: dict[str, tuple[float, float, float, float, str]] = {}

    def add_panel(
        self, x: float, y: float, w: float, h: float,
        badge: str, title: str, subtitle: str, accent: str, tint: str
    ) -> None:
        self.panels.append(f'''
  <g>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{tint}" stroke="{accent}" stroke-width="2" filter="url(#panelShadow)"/>
    <path d="M {x} {y+16} Q {x} {y} {x+16} {y} L {x+w-16} {y} Q {x+w} {y} {x+w} {y+16} L {x+w} {y+62} L {x} {y+62} Z" fill="{accent}"/>
    <rect x="{x+18}" y="{y+14}" width="34" height="34" rx="9" fill="#ffffff" fill-opacity="0.22"/>
    <text x="{x+35}" y="{y+37}" text-anchor="middle" font-family="{FONT}" font-size="18" font-weight="800" fill="#ffffff">{html.escape(badge)}</text>
    <text x="{x+64}" y="{y+31}" font-family="{FONT}" font-size="19" font-weight="700" fill="#ffffff">{html.escape(title)}</text>
    <text x="{x+64}" y="{y+51}" font-family="{FONT}" font-size="12.5" font-weight="500" fill="#ffffff" fill-opacity="0.9">{html.escape(subtitle)}</text>
  </g>''')

    def rect(
        self, nid: str, cx: float, cy: float, lines: list[str],
        kind: str = "norm", w: float = 228, h: float = 54
    ) -> None:
        fill, stroke, text_col = STYLES[kind]
        x, y = cx - w / 2, cy - h / 2
        self.boxes[nid] = (cx, cy, w, h, "rect")
        line_svg = self._multiline_text(cx, cy, lines, text_col, font_size=13.0, line_gap=16.5, bold_first=len(lines) > 1)
        self.nodes.append(
            f'  <g id="{nid}">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.8" filter="url(#nodeShadow)"/>'
            f'{line_svg}</g>'
        )

    def diamond(
        self, nid: str, cx: float, cy: float, lines: list[str],
        w: float = 236, h: float = 68
    ) -> None:
        fill, stroke, text_col = STYLES["cond"]
        hw, hh = w / 2, h / 2
        pts = f"{cx:.1f},{cy-hh:.1f} {cx+hw:.1f},{cy:.1f} {cx:.1f},{cy+hh:.1f} {cx-hw:.1f},{cy:.1f}"
        self.boxes[nid] = (cx, cy, w, h, "diamond")
        line_svg = self._multiline_text(cx, cy, lines, text_col, font_size=12.5, line_gap=15.5, bold_first=True)
        self.nodes.append(
            f'  <g id="{nid}">'
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.9" filter="url(#nodeShadow)"/>'
            f'{line_svg}</g>'
        )

    def _multiline_text(
        self, cx: float, cy: float, lines: list[str], color: str,
        font_size: float = 13.0, line_gap: float = 16.5, bold_first: bool = False
    ) -> str:
        n = len(lines)
        start_y = cy - (n - 1) * line_gap / 2 + font_size * 0.36
        out = []
        for idx, line in enumerate(lines):
            weight = "700" if (bold_first and idx == 0) else "500"
            fsize = font_size if idx == 0 else font_size - 0.6
            out.append(
                f'<text x="{cx:.1f}" y="{start_y + idx * line_gap:.1f}" text-anchor="middle" '
                f'font-family="{FONT}" font-size="{fsize:.1f}" font-weight="{weight}" fill="{color}">'
                f'{html.escape(line)}</text>'
            )
        return "".join(out)

    def port(self, nid: str, side: str) -> tuple[float, float]:
        cx, cy, w, h, _ = self.boxes[nid]
        if side == "N":
            return (cx, cy - h / 2)
        if side == "S":
            return (cx, cy + h / 2)
        if side == "W":
            return (cx - w / 2, cy)
        if side == "E":
            return (cx + w / 2, cy)
        raise ValueError(side)

    def edge(
        self, src: str, src_side: str, dst: str, dst_side: str,
        label: str = "", color: str = "#475569", dashed: bool = False,
        waypoints: list[tuple[float, float]] | None = None,
        label_pos: tuple[float, float] | None = None,
        thick: float = 1.75
    ) -> None:
        sx, sy = self.port(src, src_side)
        dx, dy = self.port(dst, dst_side)
        pts = [(sx, sy)]
        if waypoints:
            pts.extend(waypoints)
        else:
            if src_side in ("S", "N") and dst_side in ("N", "S"):
                if abs(sx - dx) < 1.0:
                    pass
                else:
                    mid_y = (sy + dy) / 2
                    pts.extend([(sx, mid_y), (dx, mid_y)])
            elif src_side in ("E", "W") and dst_side in ("W", "E"):
                if abs(sy - dy) < 1.0:
                    pass
                else:
                    mid_x = (sx + dx) / 2
                    pts.extend([(mid_x, sy), (mid_x, dy)])
            elif src_side in ("E", "W") and dst_side in ("N", "S"):
                pts.append((dx, sy))
            elif src_side in ("S", "N") and dst_side in ("E", "W"):
                pts.append((sx, dy))
        pts.append((dx, dy))

        d = self._rounded_path(pts, radius=8.0)
        marker = self._marker_for(color)
        dash_attr = ' stroke-dasharray="6,4"' if dashed else ""
        self.edges.append(
            f'  <path d="{d}" fill="none" stroke="{color}" stroke-width="{thick}"{dash_attr} marker-end="url(#{marker})"/>'
        )
        if label:
            if label_pos:
                lx, ly = label_pos
            else:
                if len(pts) == 2:
                    lx, ly = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
                else:
                    lx, ly = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
            tw = max(28.0, sum(11.5 if ord(ch) > 127 else 6.6 for ch in label) + 12.0)
            self.overlays.append(
                f'  <g><rect x="{lx - tw/2:.1f}" y="{ly - 10:.1f}" width="{tw:.1f}" height="19" rx="5" '
                f'fill="#ffffff" fill-opacity="0.94" stroke="{color}" stroke-width="0.9"/>'
                f'<text x="{lx:.1f}" y="{ly + 3.5:.1f}" text-anchor="middle" font-family="{FONT}" '
                f'font-size="11.2" font-weight="600" fill="{color}">{html.escape(label)}</text></g>'
            )

    @staticmethod
    def _marker_for(color: str) -> str:
        mapping = {
            "#475569": "arrSlate",
            "#10b981": "arrGreen",
            "#e11d48": "arrRed",
            "#d97706": "arrAmber",
            "#7c3aed": "arrPurple",
            "#2563eb": "arrBlue",
        }
        return mapping.get(color, "arrSlate")

    @staticmethod
    def _rounded_path(pts: list[tuple[float, float]], radius: float = 8.0) -> str:
        if len(pts) <= 2:
            return f"M {pts[0][0]:.1f} {pts[0][1]:.1f} L {pts[-1][0]:.1f} {pts[-1][1]:.1f}"
        parts = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
        for i in range(1, len(pts) - 1):
            p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
            dx1, dy1 = p1[0] - p0[0], p1[1] - p0[1]
            dx2, dy2 = p2[0] - p1[0], p2[1] - p1[1]
            len1 = (dx1 * dx1 + dy1 * dy1) ** 0.5
            len2 = (dx2 * dx2 + dy2 * dy2) ** 0.5
            if len1 < 1e-3 or len2 < 1e-3:
                parts.append(f"L {p1[0]:.1f} {p1[1][1]:.1f}")
                continue
            r = min(radius, len1 / 2, len2 / 2)
            ax, ay = p1[0] - dx1 / len1 * r, p1[1] - dy1 / len1 * r
            bx, by = p1[0] + dx2 / len2 * r, p1[1] + dy2 / len2 * r
            parts.append(f"L {ax:.1f} {ay:.1f} Q {p1[0]:.1f} {p1[1]:.1f} {bx:.1f} {by:.1f}")
        parts.append(f"L {pts[-1][0]:.1f} {pts[-1][1]:.1f}")
        return " ".join(parts)

    def render(self) -> str:
        header = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}">
  <defs>
    <filter id="panelShadow" x="-2%" y="-2%" width="104%" height="106%">
      <feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#0f172a" flood-opacity="0.07"/>
    </filter>
    <filter id="nodeShadow" x="-4%" y="-4%" width="108%" height="112%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-color="#0f172a" flood-opacity="0.06"/>
    </filter>
    <marker id="arrSlate" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#475569"/>
    </marker>
    <marker id="arrGreen" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#10b981"/>
    </marker>
    <marker id="arrRed" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#e11d48"/>
    </marker>
    <marker id="arrAmber" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#d97706"/>
    </marker>
    <marker id="arrPurple" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#7c3aed"/>
    </marker>
    <marker id="arrBlue" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#2563eb"/>
    </marker>
    <linearGradient id="bannerGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="55%" stop-color="#1e293b"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
  </defs>

  <!-- Canvas Background -->
  <rect x="0" y="0" width="{self.w}" height="{self.h}" rx="20" fill="#f1f5f9"/>

  <!-- Top Title Banner -->
  <rect x="28" y="22" width="{self.w - 56}" height="86" rx="16" fill="url(#bannerGrad)" filter="url(#panelShadow)"/>
  <text x="58" y="58" font-family="{FONT}" font-size="25" font-weight="800" fill="#ffffff">餐饮外卖营销秒杀与多级缓存系统 · 全链路完整业务流程蓝图</text>
  <text x="58" y="86" font-family="{FONT}" font-size="14" font-weight="500" fill="#cbd5e1">双 Redis 职责物理隔离（普通缓存 allkeys-lru ｜ 秒杀库 noeviction + AOF + Sentinel） · RocketMQ 事务半消息与分级治理 · MySQL 最终事实 + CAS 租约自愈闭环</text>

  <!-- Legend Pills -->
  <g transform="translate(1745, 38)">
    <rect x="0" y="0" width="112" height="28" rx="7" fill="#fefce8" stroke="#eab308" stroke-width="1.5"/>
    <text x="56" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#713f12">◆ 条件分支判定</text>

    <rect x="124" y="0" width="112" height="28" rx="7" fill="#fef2f2" stroke="#ef4444" stroke-width="1.5"/>
    <text x="180" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#7f1d1d">Redis 原子/缓存</text>

    <rect x="248" y="0" width="112" height="28" rx="7" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.5"/>
    <text x="304" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#1e3a8a">MySQL 事务事实</text>

    <rect x="372" y="0" width="124" height="28" rx="7" fill="#f5f3ff" stroke="#8b5cf6" stroke-width="1.5"/>
    <text x="434" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#4c1d95">RocketMQ 消息流</text>

    <rect x="508" y="0" width="108" height="28" rx="7" fill="#ecfdf5" stroke="#10b981" stroke-width="1.5"/>
    <text x="562" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#065f46">成功 / 一致终态</text>

    <rect x="628" y="0" width="116" height="28" rx="7" fill="#fff1f2" stroke="#f43f5e" stroke-width="1.5"/>
    <text x="686" y="18.5" text-anchor="middle" font-family="{FONT}" font-size="12.5" font-weight="700" fill="#881337">拦截 / 回滚 / 告警</text>

    <text x="838" y="45" text-anchor="end" font-family="{FONT}" font-size="12" font-weight="500" fill="#94a3b8">点击图片可新窗口无损缩放查看细节</text>
  </g>
'''
        body = "\n".join(self.panels + self.edges + self.nodes + self.overlays)
        return f"{header}\n{body}\n</svg>\n"


def build_diagram() -> str:
    b = SvgBuilder(W, H)

    # Panel geometry: 3 columns x 2 rows
    # Col widths = 840 each: x = 28, 900, 1772 (gaps = 32)
    # Row 1: y = 128..1138 (h = 1010)
    # Corridor: y = 1138..1198 (60px bus lane!)
    # Row 2: y = 1198..2212 (h = 1014)

    # =========================================================================
    # PANEL 1: 多级展示缓存读取链路 (x=28..868, tracks: L=176, C=448, R=720)
    # =========================================================================
    b.add_panel(
        28, 128, 840, 1010, "一",
        "多级展示缓存读取链路（CacheClient）",
        "Caffeine L1 进程内缓存 → 普通 Redis L2 逻辑过期 → 空值防穿透 / Redisson 互斥锁初始化 / 异步线程池重建",
        "#0284c7", "#f8fafc"
    )
    L1, C1, R1 = 176, 448, 720
    b.rect("p1_req", C1, 224, ["查询菜品 / 套餐 / 秒杀券列表", "Controller 参数校验通过"], "norm")
    b.diamond("p1_l1", C1, 316, ["L1 Caffeine 命中？", "(同实例单飞加载)"])
    b.rect("p1_l1_hit", L1, 316, ["直接返回 L1 缓存数据", "零网络开销（微秒级）"], "ok")

    b.rect("p1_l2_read", C1, 412, ["读取普通展示 Redis (L2)", "cacheStringRedisTemplate"], "redis")
    b.rect("p1_degrade", R1, 412, ["降级直查 MySQL 返回", "避免缓存故障阻断主业务"], "warn")

    b.diamond("p1_l2_state", C1, 514, ["L2 返回内容状态？"])
    b.rect("p1_null_hit", L1, 514, ["命中空串 \"\" 占位", "直接返回空（防缓存穿透）"], "ok")

    # Center branch: logical expire
    b.diamond("p1_exp", C1, 624, ["逻辑过期时间已到？", "(expireTime vs now)"])
    b.rect("p1_unexp", L1, 624, ["未过期 · 直接返回缓存", "热点高频正常读路径"], "ok")
    b.rect("p1_stale", C1, 730, ["已过期 · 立即返回旧值", "请求线程零阻塞等待"], "ok")
    b.rect("p1_async_lock", L1, 730, ["异步线程池抢 Redisson 锁", "lock:{key} 互斥防并发回源"], "redis")
    b.rect("p1_async_db", L1, 836, ["后台单线程查询 MySQL", "获取最新列表/详情数据"], "mysql")
    b.rect("p1_async_set", L1, 942, ["更新逻辑过期 + 物理 TTL", "附加随机抖动防缓存雪崩"], "redis")

    # Right branch: cold cache mutex init
    b.rect("p1_mutex", R1, 624, ["冷缓存抢 Redisson 互斥锁", "tryLock 最多等待 500ms"], "redis")
    b.diamond("p1_locked", R1, 730, ["成功获得互斥锁？"])
    b.rect("p1_wait_recheck", C1, 836, ["超时复查 L2 缓存", "有则返回，仍无则快速失败"], "warn")
    b.rect("p1_dc_db", R1, 836, ["Double-Check 复查 L2", "未命中则单请求查 MySQL"], "mysql")
    b.diamond("p1_db_exist", R1, 942, ["MySQL 存在数据？"])
    b.rect("p1_write_null", C1, 1054, ["写入 2min 空串 \"\" 占位", "释放锁并返回空结果"], "warn")
    b.rect("p1_write_ok", R1, 1054, ["写入逻辑过期缓存 (随机TTL)", "释放锁并返回最新数据"], "ok")

    b.edge("p1_req", "S", "p1_l1", "N")
    b.edge("p1_l1", "W", "p1_l1_hit", "E", "命中", "#10b981")
    b.edge("p1_l1", "S", "p1_l2_read", "N", "未命中")
    b.edge("p1_l2_read", "E", "p1_degrade", "W", "Redis异常", "#d97706", dashed=True)
    b.edge("p1_l2_read", "S", "p1_l2_state", "N")
    b.edge("p1_l2_state", "W", "p1_null_hit", "E", "空串占位", "#10b981")
    b.edge("p1_l2_state", "S", "p1_exp", "N", "正常JSON")
    b.edge("p1_l2_state", "E", "p1_mutex", "N", "Key缺失/损坏", "#d97706")

    b.edge("p1_exp", "W", "p1_unexp", "E", "未到期", "#10b981")
    b.edge("p1_exp", "S", "p1_stale", "N", "已到期")
    b.edge("p1_stale", "W", "p1_async_lock", "E", "提交任务", "#2563eb", dashed=True)
    b.edge("p1_async_lock", "S", "p1_async_db", "N", "抢锁成功")
    b.edge("p1_async_db", "S", "p1_async_set", "N")

    b.edge("p1_mutex", "S", "p1_locked", "N")
    b.edge("p1_locked", "W", "p1_wait_recheck", "E", "否", "#d97706",
           waypoints=[(584, 730), (584, 836)], label_pos=(584, 783))
    b.edge("p1_locked", "S", "p1_dc_db", "N", "是", "#10b981")
    b.edge("p1_dc_db", "S", "p1_db_exist", "N")
    b.edge("p1_db_exist", "W", "p1_write_null", "N", "不存在", "#d97706")
    b.edge("p1_db_exist", "S", "p1_write_ok", "N", "存在", "#10b981")

    # =========================================================================
    # PANEL 2: 缓存一致性与活动生命周期同步 (x=900..1740, L=1048, C=1320, R=1592)
    # =========================================================================
    b.add_panel(
        900, 128, 840, 1010, "二",
        "缓存写后失效与秒杀活动预热同步",
        "事务提交后 AFTER_COMMIT 精确失效 + MQ 广播清 L1 ｜ 秒杀活动快照初始化、启动自检修复与补偿重试",
        "#4f46e5", "#f8fafc"
    )
    L2, C2, R2 = 1048, 1320, 1592

    # Track L2: Display cache invalidation
    b.rect("p2_biz_mod", L2, 224, ["管理端修改菜品 / 套餐", "@Transactional 写 MySQL"], "mysql")
    b.rect("p2_ev_pub", L2, 322, ["事务提交 AFTER_COMMIT", "DisplayCacheInvalidationEvent"], "norm")
    b.rect("p2_del_l12", L2, 420, ["清理本机 L1 Caffeine", "持同把 Redisson 锁删 L2"], "redis")
    b.rect("p2_mq_bc", L2, 518, ["发送 RocketMQ 广播消息", "通知集群所有后端实例"], "mq")
    b.diamond("p2_bc_ok", L2, 624, ["广播投递成功？"])
    b.rect("p2_all_evict", L2, 736, ["各实例清 L1 并复删 L2", "多实例展示缓存最终一致"], "ok")
    b.rect("p2_ttl_fb", L2, 842, ["依赖短 L1 TTL 自动过期", "锁与物理 TTL 保底收敛"], "warn")

    b.edge("p2_biz_mod", "S", "p2_ev_pub", "N")
    b.edge("p2_ev_pub", "S", "p2_del_l12", "N")
    b.edge("p2_del_l12", "S", "p2_mq_bc", "N")
    b.edge("p2_mq_bc", "S", "p2_bc_ok", "N")
    b.edge("p2_bc_ok", "S", "p2_all_evict", "N", "成功", "#10b981")
    b.edge("p2_bc_ok", "W", "p2_ttl_fb", "W", "失败", "#d97706", dashed=True,
           waypoints=[(924, 624), (924, 842)], label_pos=(924, 733))

    # Track C2: Seckill activity lifecycle sync
    b.rect("p2_sk_admin", C2, 224, ["管理端新增/修改(仅停用态)", "或 启用 / 停用 秒杀券活动"], "norm")
    b.rect("p2_sk_tx", C2, 322, ["MySQL 事务更新 seckill_coupon", "AFTER_COMMIT 发布变更事件"], "mysql")
    b.rect("p2_sk_list", C2, 420, ["SeckillCouponCacheSyncService", "按库重建普通 Redis 可领列表"], "redis")
    b.diamond("p2_sk_act", C2, 524, ["是否涉及活动启停？"])
    b.rect("p2_sk_enable", C2, 640, ["启用：全量写秒杀 Redis Hash", "status/时间窗/stock/cleanupTime"], "redis")
    b.rect("p2_sk_disable", R2, 640, ["停用：仅改 Hash status=0", "保留已扣库存与 users/claims"], "redis")
    b.rect("p2_sk_ttl", C2, 748, ["设置结束时间 + 7 天 EXPIREAT", "保留证据供回查与对账结算"], "redis")
    b.diamond("p2_sync_err", C2, 856, ["任一步 Redis 同步失败？"])
    b.rect("p2_ready", L2, 966, ["秒杀活动预热就绪", "等待高并发领券请求"], "ok")
    b.rect("p2_comp_mq", C2, 966, ["发送至补偿 Topic", "Consumer 重新按库同步重试"], "mq")
    b.rect("p2_comp_dlq", R2, 966, ["Broker 延迟重试", "仍失败则告警介入"], "warn")

    b.edge("p2_sk_admin", "S", "p2_sk_tx", "N")
    b.edge("p2_sk_tx", "S", "p2_sk_list", "N")
    b.edge("p2_sk_list", "S", "p2_sk_act", "N")
    b.edge("p2_sk_act", "S", "p2_sk_enable", "N", "启用")
    b.edge("p2_sk_act", "E", "p2_sk_disable", "N", "停用")
    b.edge("p2_sk_enable", "S", "p2_sk_ttl", "N")
    b.edge("p2_sk_ttl", "S", "p2_sync_err", "N")
    b.edge("p2_sk_disable", "S", "p2_sync_err", "E", "", "#475569", waypoints=[(R2, 856)])
    b.edge("p2_sync_err", "W", "p2_ready", "E", "全部成功", "#10b981",
           waypoints=[(1184, 856), (1184, 966)], label_pos=(1184, 912))
    b.edge("p2_sync_err", "S", "p2_comp_mq", "N", "同步异常", "#7c3aed")
    b.edge("p2_comp_mq", "E", "p2_comp_dlq", "W", "重试", "#d97706")

    # Track R2 top: Startup repair
    b.rect("p2_boot", R2, 224, ["应用启动 ApplicationReady", "SeckillCouponStartupInitializer"], "norm")
    b.rect("p2_boot_scan", R2, 322, ["加锁预热可领列表缓存", "扫描 MySQL 未结束启用活动"], "mysql")
    b.diamond("p2_boot_chk", R2, 424, ["秒杀 Redis 5 字段完整？"])
    b.rect("p2_boot_keep", R2, 532, ["完整：保留 Redis 预扣现场", "不覆盖运行中已扣库存"], "ok")

    b.edge("p2_boot", "S", "p2_boot_scan", "N")
    b.edge("p2_boot_scan", "S", "p2_boot_chk", "N")
    b.edge("p2_boot_chk", "S", "p2_boot_keep", "N", "完整", "#10b981")
    b.edge("p2_boot_chk", "W", "p2_sk_enable", "E", "缺失重建", "#d97706", dashed=True,
           waypoints=[(1456, 424), (1456, 640)], label_pos=(1456, 532))

    # =========================================================================
    # PANEL 3: 秒杀同步入口 (x=1772..2612, L=1920, C=2192, R=2464)
    # =========================================================================
    b.add_panel(
        1772, 128, 840, 1010, "三",
        "秒杀同步入口：Lua 原子预扣 + RocketMQ 事务消息",
        "用户请求只碰秒杀 Redis · HashTag 同槽位 6 重原子校验 · 本地事务与 Broker 异常回查闭环",
        "#0d9488", "#f8fafc"
    )
    L3, C3, R3 = 1920, 2192, 2464

    b.rect("p3_req", C3, 220, ["POST /seckillCoupon/claim/{id}", "JWT 解析 userId · 生成 UUID claimId"], "norm", w=238)
    b.diamond("p3_pre", C3, 308, ["只读预检查通过？", "(可选开启拦截售罄流量)"])
    b.rect("p3_pre_rej", L3, 308, ["直接返回已抢完 / 不可领", "免发 MQ 半消息（吞吐 2.24×）"], "err")

    b.rect("p3_half", C3, 398, ["sendMessageInTransaction", "向 Broker 投递半消息（暂不可见）"], "mq")
    b.rect("p3_exec", C3, 484, ["executeLocalTransaction", "EVAL seckillCoupon.lua 原子脚本"], "redis")

    b.diamond("p3_lua_act", C3, 578, ["活动已初始化、启用中", "且 Redis TIME 在窗口内？"])
    b.rect("p3_rb_act", L3, 578, ["返回码 3/4/5/6 → ROLLBACK", "未初始化 / 已停用 / 未开始 / 已结束"], "err")

    b.diamond("p3_lua_usr", C3, 678, ["SISMEMBER 未领过(≠2)", "且剩余 stock > 0(≠1)？"])
    b.rect("p3_rb_usr", L3, 678, ["返回码 2 或 1 → ROLLBACK", "限领一张 / 秒杀券已抢完"], "err")

    b.rect("p3_deduct", C3, 776, ["HINCRBY stock -1 · SADD users", "HSET claims(claimId→userId) + TTL"], "redis")
    b.rect("p3_commit", C3, 866, ["返回码 0 → 二阶段 COMMIT", "半消息正式对下游 Consumer 可见"], "mq")
    b.rect("p3_ret_id", C3, 956, ["HTTP 返回 claimId（领取中）", "前端发起异步结果轮询"], "ok")
    b.rect("p3_poll", L3, 956, ["GET /claim/{claimId}/status", "查 user_coupon / 治理终态得结果"], "norm")

    # Right track: UNKNOWN & Broker checkLocalTransaction
    b.rect("p3_unk", R3, 484, ["Redis 超时或二阶段断连", "返回 UNKNOWN · 提示稍后查券包"], "warn")
    b.rect("p3_chk_cb", R3, 594, ["Broker 定时发起异步回查", "checkLocalTransaction(跨实例安全)"], "mq")
    b.rect("p3_chk_rds", R3, 700, ["解析消息 Header(coupon/user/claim)", "HGET 秒杀 Redis claims 核验流水"], "redis")
    b.diamond("p3_chk_has", R3, 808, ["claims 存在该 claimId？"])
    b.rect("p3_chk_rb", R3, 930, ["回查无流水 → ROLLBACK", "安全丢弃半消息（零落库）"], "err")

    b.edge("p3_req", "S", "p3_pre", "N")
    b.edge("p3_pre", "W", "p3_pre_rej", "E", "未通过", "#e11d48")
    b.edge("p3_pre", "S", "p3_half", "N", "通过")
    b.edge("p3_half", "S", "p3_exec", "N", "同步回调")
    b.edge("p3_exec", "E", "p3_unk", "W", "超时/异常", "#d97706", dashed=True)
    b.edge("p3_exec", "S", "p3_lua_act", "N")
    b.edge("p3_lua_act", "W", "p3_rb_act", "E", "否", "#e11d48")
    b.edge("p3_lua_act", "S", "p3_lua_usr", "N", "是")
    b.edge("p3_lua_usr", "W", "p3_rb_usr", "E", "已领/售罄", "#e11d48")
    b.edge("p3_lua_usr", "S", "p3_deduct", "N", "校验通过", "#10b981")
    b.edge("p3_deduct", "S", "p3_commit", "N")
    b.edge("p3_commit", "S", "p3_ret_id", "N")
    b.edge("p3_ret_id", "W", "p3_poll", "E", "轮询", "#2563eb", dashed=True)

    b.edge("p3_unk", "S", "p3_chk_cb", "N")
    b.edge("p3_chk_cb", "S", "p3_chk_rds", "N")
    b.edge("p3_chk_rds", "S", "p3_chk_has", "N")
    b.edge("p3_chk_has", "S", "p3_chk_rb", "N", "不存在", "#e11d48")
    b.edge("p3_chk_has", "W", "p3_commit", "E", "存在→COMMIT", "#10b981",
           waypoints=[(2328, 808), (2328, 866)], label_pos=(2345, 837))

    # =========================================================================
    # PANEL 4: 异步消费与 MySQL 独立事务落库 (x=28..868, L=176, C=448, R=720)
    # =========================================================================
    b.add_panel(
        28, 1198, 840, 1014, "四",
        "RocketMQ 异步消费与 MySQL 独立事务落库",
        "削峰解耦前端流量 · claimId 幂等放行 + 一人一券校验 + 条件扣库存 + 唯一索引兜底",
        "#2563eb", "#f8fafc"
    )
    b.rect("p4_recv", C1, 1292, ["SeckillCouponClaimConsumer", "异步接收已 COMMIT 领取消息"], "mq")
    b.diamond("p4_codec", C1, 1384, ["MessageCodec 解码成功", "必填齐全 且 schemaVersion=1？"])
    b.rect("p4_bad_msg", R1, 1384, ["INVALID / UNSUPPORTED", "非法格式或不支持版本"], "err")

    b.rect("p4_tx", C1, 1478, ["进入 persist() 独立 @Transactional", "以 MySQL 作为最终业务事实"], "mysql")
    b.diamond("p4_idem", C1, 1572, ["按 claimId 查 user_coupon", "记录是否已存在？"])
    b.rect("p4_idem_ok", L1, 1572, ["归属一致 · 判定重复投递", "幂等成功返回（不重复扣库存）"], "ok")
    b.rect("p4_id_conf", R1, 1572, ["数据不一致异常", "CLAIM_ID_CONFLICT"], "err")

    b.diamond("p4_claimed", C1, 1672, ["按 (coupon_id, user_id)", "查用户是否已领过该券？"])
    b.rect("p4_usr_dup", R1, 1672, ["一人一券冲突异常", "USER_ALREADY_CLAIMED"], "warn")

    b.diamond("p4_coupon_ok", C1, 1772, ["查询 seckill_coupon 存在", "且 claimEndTime 非空？"])
    b.rect("p4_no_cpn", R1, 1772, ["活动记录缺失异常", "COUPON_NOT_FOUND"], "warn")

    b.rect("p4_dec", C1, 1868, ["UPDATE seckill_coupon 扣库存", "SET stock = stock - 1 WHERE stock > 0"], "mysql", w=236)
    b.diamond("p4_rows", C1, 1962, ["条件扣减受影响行数 == 1？"])
    b.rect("p4_stk_conf", R1, 1962, ["MySQL 库存不足冲突", "MYSQL_STOCK_CONFLICT"], "warn")

    b.rect("p4_ins", C1, 2058, ["INSERT user_coupon 领券明细", "唯一索引 claim_id & (coupon,user)"], "mysql", w=236)
    b.rect("p4_db_err", R1, 2058, ["DuplicateKey / DataAccess", "唯一键竞争或数据库访问异常"], "warn")
    b.rect("p4_ack", C1, 2152, ["提交 MySQL 事务 · 返回 ACK", "用户轮询接口可见 SUCCESS"], "ok")

    b.edge("p4_recv", "S", "p4_codec", "N")
    b.edge("p4_codec", "E", "p4_bad_msg", "W", "不合法", "#e11d48")
    b.edge("p4_codec", "S", "p4_tx", "N", "合法")
    b.edge("p4_tx", "S", "p4_idem", "N")
    b.edge("p4_idem", "W", "p4_idem_ok", "E", "已存在一致", "#10b981")
    b.edge("p4_idem", "E", "p4_id_conf", "W", "归属冲突", "#e11d48")
    b.edge("p4_idem", "S", "p4_claimed", "N", "未落库")
    b.edge("p4_claimed", "E", "p4_usr_dup", "W", "已领过", "#d97706")
    b.edge("p4_claimed", "S", "p4_coupon_ok", "N", "未领过")
    b.edge("p4_coupon_ok", "E", "p4_no_cpn", "W", "不存在", "#d97706")
    b.edge("p4_coupon_ok", "S", "p4_dec", "N", "存在")
    b.edge("p4_dec", "S", "p4_rows", "N")
    b.edge("p4_rows", "E", "p4_stk_conf", "W", "0行", "#d97706")
    b.edge("p4_rows", "S", "p4_ins", "N", "影响1行", "#10b981")
    b.edge("p4_ins", "E", "p4_db_err", "W", "异常", "#d97706", dashed=True)
    b.edge("p4_ins", "S", "p4_ack", "N", "插入成功", "#10b981")
    b.edge("p4_idem_ok", "S", "p4_ack", "W", "直接ACK", "#10b981",
           waypoints=[(L1, 2152)], label_pos=(L1, 1860))

    # =========================================================================
    # PANEL 5: 选择性重试、死信与治理分流 (x=900..1740, L=1048, C=1320, R=1592)
    # =========================================================================
    b.add_panel(
        900, 1198, 840, 1014, "五",
        "异常分级路由：选择性重试 · 死信队列 · 治理 Topic",
        "RetryPolicy 白名单分类 · 同步发送治理消息成功后才允许原消息 ACK（零失败事实丢失）",
        "#d97706", "#f8fafc"
    )
    b.rect("p5_entry", C2, 1296, ["捕获消费端落库 / 解码异常", "SeckillCouponClaimRetryPolicy 分类"], "warn")
    b.diamond("p5_pol", C2, 1404, ["FailureAction 三级分流？"])

    # L2: RETRY -> DLQ
    b.rect("p5_retry", L2, 1522, ["RETRY：瞬时 DB 异常", "或首次唯一键并发竞争"], "warn")
    b.rect("p5_rethrow", L2, 1622, ["向 Broker 抛出原异常", "触发 RocketMQ 延迟等级重投"], "mq")
    b.diamond("p5_max5", L2, 1726, ["重投次数 ≤ 5 次？"])
    b.rect("p5_redeliv", L2, 1834, ["退避到期后重新投递", "回到流程四 Consumer 幂等消费"], "mq")
    b.rect("p5_dlq", L2, 1938, ["超过上限转入死信队列 %DLQ%", "DeadLetterConsumer 接管"], "err")

    # C2: RECONCILE
    b.rect("p5_rec", C2, 1522, ["RECONCILE：MySQL 库存冲突", "已领过 / 券缺失 / 重试后仍冲突"], "warn")
    b.rect("p5_rec_pack", C2, 1622, ["保留原始消息体、claimId", "投递次数与稳定失败码"], "norm")

    # R2: QUARANTINE
    b.rect("p5_qua", R2, 1522, ["QUARANTINE：脏消息 / 版本不符", "claimId 篡改冲突 / 未知异常"], "err")
    b.rect("p5_qua_pack", R2, 1622, ["立即隔离不盲目重试", "输出 SECKILL_GOVERNANCE 告警"], "err")

    # Converge to Governance Topic
    b.rect("p5_gov_pub", C2, 1834, ["FailureProducer 同步发送", "独立治理 Topic 消息"], "mq")
    b.diamond("p5_pub_ok", C2, 1942, ["治理消息同步发送成功？"])
    b.rect("p5_no_ack", R2, 1942, ["继续抛异常拒绝 ACK 原消息", "交由 Broker 重投防事实丢失"], "err")
    b.rect("p5_fc_save", C2, 2054, ["原消息 ACK · FailureConsumer", "幂等写入 seckill_coupon_claim_failure"], "mysql")
    b.rect("p5_init_st", C2, 2150, ["初始治理态：RECONCILE_PENDING", "DEAD_LETTERED ｜ QUARANTINED"], "mq")

    b.edge("p5_entry", "S", "p5_pol", "N")
    b.edge("p5_pol", "W", "p5_retry", "N", "RETRY", "#d97706")
    b.edge("p5_pol", "S", "p5_rec", "N", "RECONCILE", "#2563eb")
    b.edge("p5_pol", "E", "p5_qua", "N", "QUARANTINE", "#e11d48")

    b.edge("p5_retry", "S", "p5_rethrow", "N")
    b.edge("p5_rethrow", "S", "p5_max5", "N")
    b.edge("p5_max5", "S", "p5_redeliv", "N", "是(≤5次)", "#2563eb")
    b.edge("p5_max5", "W", "p5_dlq", "W", "耗尽(>5次)", "#e11d48",
           waypoints=[(924, 1726), (924, 1938)], label_pos=(924, 1832))

    b.edge("p5_rec", "S", "p5_rec_pack", "N")
    b.edge("p5_rec_pack", "S", "p5_gov_pub", "N")
    b.edge("p5_qua", "S", "p5_qua_pack", "N")
    b.edge("p5_qua_pack", "S", "p5_gov_pub", "E", "", "#e11d48", waypoints=[(R2, 1834)])
    b.edge("p5_dlq", "E", "p5_gov_pub", "W", "死信转治理", "#7c3aed",
           waypoints=[(1182, 1938), (1182, 1834)], label_pos=(1182, 1888))

    b.edge("p5_gov_pub", "S", "p5_pub_ok", "N")
    b.edge("p5_pub_ok", "E", "p5_no_ack", "W", "发送失败", "#e11d48")
    b.edge("p5_pub_ok", "S", "p5_fc_save", "N", "发送成功", "#10b981")
    b.edge("p5_fc_save", "S", "p5_init_st", "N")

    # =========================================================================
    # PANEL 6: CAS+租约对账修复与总账核对 (x=1772..2612, L=1920, C=2192, R=2464)
    # =========================================================================
    b.add_panel(
        1772, 1198, 840, 1014, "六",
        "CAS + 租约对账自愈（6A / 6B）与活动总账结算（6C）",
        "多实例无锁竞争抢占租约 · 按 Redis 预扣证据受控补单 · 五维账本等式最终一致性审计",
        "#7c3aed", "#f8fafc"
    )
    # 6A (L3) & 6B (C3)
    b.rect("p6_6a_task", L3, 1296, ["6A ReconciliationTask (每30s)", "扫描待对账 / 死信 / 到期复查单"], "norm")
    b.rect("p6_6a_cas", L3, 1392, ["CAS + 租约 token 抢占 PROCESSING", "防多实例重复处理 · 宕机过期接管"], "mysql")
    b.diamond("p6_6a_ev", L3, 1498, ["核对 MySQL 事实", "与秒杀 Redis 证据？"])
    b.rect("p6_6a_res", L3, 1612, ["MySQL 已有该 claimId", "直接标记 RESOLVED（无需补单）"], "ok")
    b.rect("p6_6a_rck", L3, 1712, ["证据暂缺且 < 30 分钟", "退避流转 RECHECK_PENDING"], "warn")
    b.rect("p6_6a_man", L3, 1812, ["证据冲突 / 缺失超 30 分钟", "或隔离态 → MANUAL_REQUIRED"], "err")

    b.rect("p6_6b_pend", C3, 1498, ["Redis claims+users 证据完整", "流转至 REPAIR_PENDING"], "redis")
    b.rect("p6_6b_cas", C3, 1604, ["6B CAS + 租约抢占 REPAIRING", "进入受控补写执行器"], "mysql")
    b.rect("p6_6b_exec", C3, 1704, ["ClaimRepairExecutor", "直接复用 persist() 事务补落库"], "mysql")
    b.diamond("p6_6b_ok", C3, 1808, ["补单成功且二次查库确认？"])
    b.rect("p6_6b_res", C3, 1924, ["更新治理单为 RESOLVED", "落库冲突/死信 48~54s 自动自愈"], "ok")
    b.rect("p6_6b_ret", L3, 1924, ["瞬时异常：退回 REPAIR_PENDING", "耗尽/业务冲突：MANUAL_REQUIRED"], "warn")

    # 6C (R3)
    b.rect("p6_6c_task", R3, 1296, ["6C SettlementTask (每分15s)", "为已结束活动创建总结算记录"], "norm")
    b.rect("p6_6c_cas", R3, 1392, ["CAS + 租约抢占活动结算单", "读取 MySQL 总库存/余量/领取数"], "mysql")
    b.rect("p6_6c_snap", R3, 1498, ["只读 Lua 原子读取秒杀 Redis", "剩余库存 · users数 · claims数"], "redis")
    b.rect("p6_6c_unres", R3, 1604, ["统计该活动未解决治理单数量", "unresolvedFailureCount"], "mysql")
    b.diamond("p6_6c_eq", R3, 1720, ["五维已领数全部相等", "且未解决治理单 == 0？"])
    b.rect("p6_6c_con", R3, 1852, ["标记 CONSISTENT（总账完全一致）", "总-MySQL余=MySQL领=users=claims"], "ok")
    b.rect("p6_6c_rck", C3, 2046, ["结束 < 2h：RECHECK_PENDING", "等待 6A/6B 对账补单完成后复核"], "warn")
    b.rect("p6_6c_man", R3, 2046, ["结束 ≥ 2h 仍不一致或快照丢失", "标记 MANUAL_REQUIRED 告警人工"], "err")

    b.edge("p6_6a_task", "S", "p6_6a_cas", "N")
    b.edge("p6_6a_cas", "S", "p6_6a_ev", "N")
    b.edge("p6_6a_ev", "S", "p6_6a_res", "N", "已落库", "#10b981")
    b.edge("p6_6a_ev", "E", "p6_6b_pend", "W", "证据完整", "#2563eb")
    b.edge("p6_6a_ev", "W", "p6_6a_rck", "W", "暂缺", "#d97706",
           waypoints=[(1794, 1498), (1794, 1712)], label_pos=(1794, 1620))
    b.edge("p6_6a_ev", "W", "p6_6a_man", "W", "冲突/超时", "#e11d48",
           waypoints=[(1794, 1498), (1794, 1812)])

    b.edge("p6_6b_pend", "S", "p6_6b_cas", "N")
    b.edge("p6_6b_cas", "S", "p6_6b_exec", "N")
    b.edge("p6_6b_exec", "S", "p6_6b_ok", "N")
    b.edge("p6_6b_ok", "S", "p6_6b_res", "N", "通过", "#10b981")
    b.edge("p6_6b_ok", "W", "p6_6b_ret", "E", "异常/超限", "#d97706",
           waypoints=[(2056, 1808), (2056, 1924)], label_pos=(2056, 1866))

    b.edge("p6_6c_task", "S", "p6_6c_cas", "N")
    b.edge("p6_6c_cas", "S", "p6_6c_snap", "N")
    b.edge("p6_6c_snap", "S", "p6_6c_unres", "N")
    b.edge("p6_6c_unres", "S", "p6_6c_eq", "N")
    b.edge("p6_6c_eq", "S", "p6_6c_con", "N", "完全一致", "#10b981")
    b.edge("p6_6c_eq", "W", "p6_6c_rck", "N", "不等(<2h)", "#d97706",
           waypoints=[(2325, 1720), (2325, 1990), (C3, 1990)], label_pos=(2265, 1990))
    b.edge("p6_6c_eq", "E", "p6_6c_man", "E", "不等(≥2h)", "#e11d48",
           waypoints=[(2594, 1720), (2594, 2046)], label_pos=(2594, 1935))

    # =========================================================================
    # CROSS-PANEL MAIN DATAFLOW BRIDGES (Connecting 2->3->4->5->6!)
    # =========================================================================
    # Bridge A: Panel 2 (活动快照 EXPIREAT 就绪) -> Panel 3 (Lua 原子预扣) via clean channel
    b.edge(
        "p2_sk_ttl", "E", "p3_exec", "W",
        "", "#0d9488", dashed=True,
        waypoints=[(1456, 748), (1456, 788), (1756, 788), (1756, 484)], thick=2.2
    )
    b.overlays.append(
        f'  <g><rect x="1718" y="446" width="76" height="20" rx="5" fill="#f0fdfa" stroke="#0d9488" stroke-width="1"/>'
        f'<text x="1756" y="460" text-anchor="middle" font-family="{FONT}" font-size="11.2" font-weight="700" fill="#0f766e">快照就绪 ▶</text></g>'
    )

    # Bridge B: Panel 3 (二阶段 COMMIT) -> Corridor -> Panel 4 (Consumer 接收)
    b.edges.append(
        f'  <path d="M {C3+114:.1f} 878 L 2318 878 Q 2326 878 2326 886 L 2326 1160 Q 2326 1168 2318 1168 L {C1+8:.1f} 1168 Q {C1:.1f} 1168 {C1:.1f} 1176 L {C1:.1f} {b.port("p4_recv", "N")[1]:.1f}" '
        f'fill="none" stroke="#7c3aed" stroke-width="2.6" marker-end="url(#arrPurple)"/>'
    )
    b.overlays.append(
        f'  <g><rect x="1090" y="1156" width="460" height="23" rx="6" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1.2"/>'
        f'<text x="1320" y="1171.5" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="#5b21b6">'
        f'◀ RocketMQ 异步投递已 COMMIT 领取消息（Topic: sky-seckill-coupon-claim）</text></g>'
    )

    # Bridge C: Panel 4 (右列全部落库/解码异常总线) -> Panel 5 (RetryPolicy 入口)
    for err_id in ("p4_bad_msg", "p4_id_conf", "p4_usr_dup", "p4_no_cpn", "p4_stk_conf", "p4_db_err"):
        ex, ey = b.port(err_id, "E")
        b.edges.append(
            f'  <path d="M {ex:.1f} {ey:.1f} L 852 {ey:.1f}" fill="none" stroke="#d97706" stroke-width="2.0"/>'
        )
    b.edges.append(
        f'  <path d="M 852 2058 L 852 1304 Q 852 1296 860 1296 L {b.port("p5_entry", "W")[0]:.1f} 1296" '
        f'fill="none" stroke="#d97706" stroke-width="2.5" marker-end="url(#arrAmber)"/>'
    )
    b.overlays.append(
        f'  <g><rect x="846" y="1264" width="76" height="20" rx="5" fill="#fffbeb" stroke="#d97706" stroke-width="1"/>'
        f'<text x="884" y="1278" text-anchor="middle" font-family="{FONT}" font-size="11.2" font-weight="700" fill="#b45309">异常分流 ▶</text></g>'
    )

    # Bridge D: Panel 5 (治理表落库初始状态) -> Panel 6 (6A 对账任务抢占)
    b.edge(
        "p5_init_st", "E", "p6_6a_task", "W",
        "", "#7c3aed", dashed=False,
        waypoints=[(1756, 2150), (1756, 1296)], thick=2.5
    )
    b.overlays.append(
        f'  <g><rect x="1718" y="1264" width="76" height="20" rx="5" fill="#f5f3ff" stroke="#7c3aed" stroke-width="1"/>'
        f'<text x="1756" y="1278" text-anchor="middle" font-family="{FONT}" font-size="11.2" font-weight="700" fill="#6d28d9">治理入表 ▶</text></g>'
    )

    return b.render()


if __name__ == "__main__":
    SVG_PATH.write_text(build_diagram(), encoding="utf-8")
    print(f"Wrote {SVG_PATH} ({SVG_PATH.stat().st_size} bytes)")
