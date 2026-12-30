"""Stair features shared with the original Webots prototype."""

import math
from typing import List, Optional, Tuple
import cv2
import numpy as np


def get_trapezoid_bounds_at_y(
    trap_pts: np.ndarray, y_position: float
) -> Optional[Tuple[float, float]]:
    top_y = float(min(trap_pts[0][1], trap_pts[1][1]))
    bottom_y = float(max(trap_pts[2][1], trap_pts[3][1]))
    if bottom_y <= top_y:
        return None
    top_left, top_right = float(trap_pts[0][0]), float(trap_pts[1][0])
    bottom_left, bottom_right = float(trap_pts[3][0]), float(trap_pts[2][0])
    t = float(np.clip((float(y_position) - top_y) / (bottom_y - top_y), 0.0, 1.0))
    return top_left + t * (bottom_left - top_left), top_right + t * (bottom_right - top_right)


def has_step_nosing_contrast(
    gray_full: np.ndarray, cx1: int, cy1: int, cx2: int, cy2: int, min_ratio: float = 0.28
) -> bool:
    """Verify genuine dark tactile step-nosing band along the segment normal sandwiched between
    lighter concrete/yellow treads on BOTH sides (works at 320x240..640x480 and +-36 deg oblique angles!),
    completely rejecting corridor floor tile grout, wall baseboards, and single-sided shadow edges!
    """
    fh, fw = gray_full.shape[:2]
    dx = float(cx2 - cx1)
    dy = float(cy2 - cy1)
    seg_len = math.hypot(dx, dy)
    if seg_len < 4.0:
        return False
    # Unit normal pointing downward across the step edge
    nx = -dy / seg_len
    ny = dx / seg_len
    if ny < 0.0:
        nx, ny = -nx, -ny

    scale_y = max(0.50, fh / 480.0)
    r_in = max(2, int(round(3.0 * scale_y)))
    r_out = max(9, int(round(12.0 * scale_y)))

    n_samples = 16
    strong_cols = 0
    valid_cols = 0
    for k in range(n_samples):
        u = (k + 0.5) / n_samples
        xs_f = cx1 + u * dx
        ys_f = cy1 + u * dy
        margin = r_out + 2
        if xs_f < margin or xs_f >= (fw - margin) or ys_f < margin or ys_f >= (fh - margin):
            continue
        prof = [
            int(gray_full[int(round(ys_f + d * ny)), int(round(xs_f + d * nx))])
            for d in range(-r_out, r_out + 1)
        ]
        valid_cols += 1
        c_idx = r_out
        c_min = min(prof[c_idx - r_in : c_idx + r_in + 1])
        # At 320x240, anti-aliased charcoal step nosings have c_min <= 88 with >= 32 bilateral contrast,
        # whereas corridor tile grout & perforated railings have c_min >= 94..115 and contrast <= 18!
        if c_min > 88:
            continue
        above_max = max(prof[:c_idx])
        below_max = max(prof[c_idx + 1 :])
        if (above_max - c_min) >= 32 and (below_max - c_min) >= 32:
            strong_cols += 1
    return valid_cols >= 4 and (strong_cols / float(valid_cols)) >= min_ratio


def _extract_tiers_for_seed_angle(
    horiz_segments: List[Tuple[int, int, int, int, float, float]],
    seg_lengths: List[float],
    seed_ang: float,
    trap_pts: np.ndarray,
    frame_width: int,
    gray_full: Optional[np.ndarray],
    min_tier_gap: int,
) -> List[Tuple[int, int, int, int]]:
    inliers = [
        (s, seg_lengths[j]) for j, s in enumerate(horiz_segments) if abs(s[5] - seed_ang) <= 5.5
    ]
    if not inliers:
        return []
    w_tot = max(1e-6, sum(w_l for _, w_l in inliers))
    dom_ang = sum(s[5] * w_l for s, w_l in inliers) / w_tot
    dom_slope = math.tan(math.radians(dom_ang))
    x_ref = sum(0.5 * (s[0] + s[2]) * w_l for s, w_l in inliers) / w_tot

    proj_segs: List[Tuple[int, int, int, int, float, float]] = []
    for s, _ in inliers:
        xm = 0.5 * (s[0] + s[2])
        ym = 0.5 * (s[1] + s[3])
        y_proj = ym + dom_slope * (x_ref - xm)
        proj_segs.append((s[0], s[1], s[2], s[3], y_proj, s[5]))

    segments = sorted(proj_segs, key=lambda item: item[4])
    clusters: List[List[Tuple[int, int, int, int, float, float]]] = [[segments[0]]]
    for seg in segments[1:]:
        last_y = clusters[-1][-1][4]
        first_y = clusters[-1][0][4]
        if (seg[4] - last_y) < min_tier_gap and (seg[4] - first_y) < (min_tier_gap * 1.65):
            clusters[-1].append(seg)
        else:
            clusters.append([seg])

    min_tier_w = max(14.0, frame_width * 0.068)
    merged_tiers: List[Tuple[int, int, int, int]] = []
    for cluster in clusters:
        y_ref_mean = float(np.mean([item[4] for item in cluster]))
        x_min = int(min(item[0] for item in cluster))
        x_max = int(max(item[2] for item in cluster))
        y_mid_actual = y_ref_mean + dom_slope * (0.5 * (x_min + x_max) - x_ref)

        bounds = get_trapezoid_bounds_at_y(trap_pts, y_mid_actual)
        if bounds is None:
            continue
        lane_left, lane_right = bounds
        if float(x_max - x_min) < min_tier_w:
            continue

        margin = frame_width * 0.015
        cx1 = max(x_min, int(lane_left - margin))
        cx2 = min(x_max, int(lane_right + margin))
        if (cx2 - cx1) >= min_tier_w:
            cy1 = int(round(y_ref_mean + dom_slope * (cx1 - x_ref)))
            cy2 = int(round(y_ref_mean + dom_slope * (cx2 - x_ref)))
            if gray_full is not None and not has_step_nosing_contrast(
                gray_full, cx1, cy1, cx2, cy2, min_ratio=0.26
            ):
                continue
            merged_tiers.append((cx1, cy1, cx2, cy2))
    return merged_tiers


def cluster_and_merge_steps(
    horiz_segments: List[Tuple[int, int, int, int, float, float]],
    trap_pts: np.ndarray,
    frame_width: int,
    gray_full: Optional[np.ndarray] = None,
    min_tier_gap: int = 4,
) -> List[Tuple[int, int, int, int]]:
    """Evaluate up to 4 distinct parallel angle modes (>=8 deg apart) so diagonal tread hazard stripes
    never mask straight or oblique parallel step nosings (-35..+38 deg)!"""
    if not horiz_segments:
        return []

    seg_lengths = [math.hypot(s[2] - s[0], s[3] - s[1]) for s in horiz_segments]
    scored_angles: List[Tuple[float, float]] = []
    for s_i in horiz_segments:
        a0 = s_i[5]
        w_sum = sum(
            seg_lengths[j] for j, s_j in enumerate(horiz_segments) if abs(s_j[5] - a0) <= 5.5
        )
        scored_angles.append((w_sum, a0))
    scored_angles.sort(reverse=True)

    candidate_seeds: List[float] = [scored_angles[0][1]]
    for _, ang_cand in scored_angles[1:]:
        if all(abs(ang_cand - prev_a) >= 8.0 for prev_a in candidate_seeds):
            candidate_seeds.append(ang_cand)
            if len(candidate_seeds) >= 4:
                break

    min_req_hint = 3 if len(horiz_segments) >= 10 else 4
    best_tiers: List[Tuple[int, int, int, int]] = []
    best_rank = (-1, -1, -1.0)
    for seed_a in candidate_seeds:
        tiers = _extract_tiers_for_seed_angle(
            horiz_segments, seg_lengths, seed_a, trap_pts, frame_width, gray_full, min_tier_gap
        )
        v_ok, v_sc = validate_stair_perspective(tiers, trap_pts, min_tiers_req=min_req_hint)
        rank = (1 if v_ok else 0, len(tiers), v_sc)
        if rank > best_rank:
            best_rank = rank
            best_tiers = tiers
    return best_tiers


def validate_stair_perspective(
    merged_tiers: List[Tuple[int, int, int, int]],
    trap_pts: np.ndarray,
    min_tiers_req: int = 4,
) -> Tuple[bool, float]:
    if len(merged_tiers) < min_tiers_req:
        return False, 0.0
    tiers = sorted(merged_tiers, key=lambda item: 0.5 * (item[1] + item[3]))
    ys = np.array([0.5 * (t[1] + t[3]) for t in tiers], dtype=np.float32)
    widths = np.array([math.hypot(t[2] - t[0], t[3] - t[1]) for t in tiers], dtype=np.float32)
    gaps = np.diff(ys)
    if len(gaps) < max(2, min_tiers_req - 1):
        return False, 0.0

    trap_top_y = float(min(trap_pts[0][1], trap_pts[1][1]))
    trap_bottom_y = float(max(trap_pts[2][1], trap_pts[3][1]))
    trap_height = max(1.0, trap_bottom_y - trap_top_y)

    if float(ys[-1] - ys[0]) / trap_height < 0.055:
        return False, 0.0

    min_gap = max(2.2, trap_height * 0.012)
    max_gap = trap_height * 0.38
    valid_gap_ratio = float(np.mean((gaps >= min_gap) & (gaps <= max_gap)))

    # Exclude bottom- or side-border-clipped oblique steps from chord-width growth check!
    clip_y = trap_bottom_y - max(6.0, trap_height * 0.07)
    unclipped: List[float] = []
    for t_i, w_i in zip(tiers, widths):
        ym_i = 0.5 * (t_i[1] + t_i[3])
        b_i = get_trapezoid_bounds_at_y(trap_pts, ym_i)
        side_clipped = (b_i is not None) and (t_i[0] <= b_i[0] + 6 or t_i[2] >= b_i[1] - 6)
        if max(t_i[1], t_i[3]) < clip_y and not side_clipped:
            unclipped.append(float(w_i))

    chk_widths = np.asarray(unclipped if len(unclipped) >= 2 else widths, dtype=np.float32)
    width_changes = np.diff(chk_widths)
    width_growth_ratio = (
        float(np.mean(width_changes >= (-0.35 * chk_widths[:-1])))
        if len(width_changes) > 0
        else 1.0
    )
    span_ratio = float(np.max(widths)) / float(max(1.0, np.min(chk_widths[:2])))

    perspective_score = (
        0.58 * valid_gap_ratio + 0.24 * width_growth_ratio + 0.18 * min(1.0, span_ratio / 1.10)
    )
    req_gap = 0.80 if len(merged_tiers) == 3 else 0.58
    is_valid = (
        valid_gap_ratio >= req_gap
        and width_growth_ratio >= 0.35
        and span_ratio >= 0.58
        and perspective_score >= 0.56
    )
    return is_valid, perspective_score


def detect_stairwell_in_trapezoid(
    frame: np.ndarray,
    detection_trap_pts: np.ndarray,
    score_threshold: float = 0.60,
) -> Tuple[bool, float, List[Tuple[int, int, int, int]], int, float]:
    frame_h, frame_w = frame.shape[:2]
    x_min_b = max(0, int(np.min(detection_trap_pts[:, 0])))
    x_max_b = min(frame_w, int(np.max(detection_trap_pts[:, 0])) + 1)
    y_min_b = max(0, int(np.min(detection_trap_pts[:, 1])))
    y_max_b = min(frame_h, int(np.max(detection_trap_pts[:, 1])) + 1)

    if x_max_b <= x_min_b or y_max_b <= y_min_b:
        return False, 0.0, [], 0, 0.0

    roi = frame[y_min_b:y_max_b, x_min_b:x_max_b]
    roi_h, roi_w = roi.shape[:2]
    if roi_h <= 0 or roi_w <= 0:
        return False, 0.0, [], 0, 0.0

    mask = np.zeros((roi_h, roi_w), dtype=np.uint8)
    shifted_pts = detection_trap_pts - np.array([x_min_b, y_min_b], dtype=np.int32)
    cv2.fillPoly(mask, [shifted_pts.astype(np.int32)], 255)
    mask = cv2.erode(mask, np.ones((3, 3), dtype=np.uint8), iterations=1)

    gray_full = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = gray_full[y_min_b:y_max_b, x_min_b:x_max_b]
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    sobel_y = cv2.Sobel(blur, cv2.CV_16S, 0, 1, ksize=3)
    abs_sobel_y = cv2.convertScaleAbs(sobel_y)
    edges = cv2.Canny(abs_sobel_y, 24, 78, apertureSize=3)
    edges = cv2.bitwise_and(edges, edges, mask=mask)

    scale_w = max(0.55, frame_w / 480.0)
    min_line_len = max(12, int(round(frame_w * 0.060)))
    hough_thresh = max(13, int(round(20 * scale_w)))
    max_line_gap = max(12, int(round(22 * scale_w)))
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180.0,
        threshold=hough_thresh,
        minLineLength=min_line_len,
        maxLineGap=max_line_gap,
    )

    x_ref = 0.55 * frame_w
    raw_horiz_segments: List[Tuple[int, int, int, int, float, float]] = []
    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = [int(v) for v in line[0]]
            if x1 > x2:
                x1, x2, y1, y2 = x2, x1, y2, y1
            dx, dy = x2 - x1, y2 - y1
            if dx == 0:
                continue
            signed_ang = math.degrees(math.atan2(dy, dx))
            length = float(math.hypot(dx, dy))
            # Support BOTH straight (-90 deg) AND oblique (+-30 deg diagonal) approaches from West or East!
            if -35.0 <= signed_ang <= 38.0 and length >= min_line_len:
                gx1, gy1 = x_min_b + x1, y_min_b + y1
                gx2, gy2 = x_min_b + x2, y_min_b + y2
                if not has_step_nosing_contrast(gray_full, gx1, gy1, gx2, gy2, min_ratio=0.26):
                    continue
                slope = dy / float(dx)
                y_ref = gy1 + slope * (x_ref - gx1)
                raw_horiz_segments.append((gx1, gy1, gx2, gy2, y_ref, signed_ang))

    merged_tiers = cluster_and_merge_steps(
        raw_horiz_segments,
        trap_pts=detection_trap_pts,
        frame_width=frame_w,
        gray_full=gray_full,
        min_tier_gap=max(3, int(round(frame_h * 0.016))),
    )
    num_tiers = len(merged_tiers)
    num_raw_lines = len(raw_horiz_segments)
    # Close or oblique stair approaches where bottom steps already passed below/side of camera leave 3 crisp tiers
    # with >=10 high-contrast raw nosing segments (corridors/railings have <=1 tier!).
    min_req = 3 if num_raw_lines >= 10 else 4
    perspective_valid, perspective_score = validate_stair_perspective(
        merged_tiers, detection_trap_pts, min_tiers_req=min_req
    )

    if num_tiers < min_req or num_raw_lines < 5 or not perspective_valid:
        raw_score = min(0.18, num_tiers * 0.025 + perspective_score * 0.06)
        is_stair_now = False
    else:
        tier_score = min(1.0, num_tiers / 4.0)
        line_score = min(1.0, num_raw_lines / 9.0)
        raw_score = 0.42 * tier_score + 0.20 * line_score + 0.38 * perspective_score
        is_stair_now = raw_score >= score_threshold

    return is_stair_now, raw_score, merged_tiers, num_raw_lines, perspective_score
