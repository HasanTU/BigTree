"""Render a Thai research report from the pipeline metrics JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence


def render_report(metrics: dict[str, Any], charts: Sequence[str] = ()) -> str:
    q1 = metrics["q1_temporal_analysis"]
    q2 = metrics["q2_group_comparison"]
    q3 = metrics["q3_correlation_analysis"]
    multi = metrics["multivariate_confounder_analysis"]

    q2_significant = q2["is_statistically_significant"]
    q3_significant = q3["pearson_p_value"] < 0.05 or q3["spearman_p_value"] < 0.05
    multi_significant = (
        multi["f_p_value"] < 0.05
        or multi["p_value_green_space"] < 0.05
        or multi["p_value_river_distance"] < 0.05
    )
    if q2_significant or q3_significant or multi_significant:
        summary = (
            "อย่างน้อยหนึ่งการทดสอบมีค่า p ต่ำกว่า 0.05 รายละเอียดและทิศทางของผลแสดงในแต่ละหัวข้อ "
            "ผลดังกล่าวยังไม่ยืนยันเหตุและผล"
        )
    else:
        summary = (
            "ข้อมูลชุดนี้ยังไม่พบหลักฐานทางสถิติว่าพื้นที่สีเขียวสัมพันธ์กับอุณหภูมิเฉลี่ยที่ต่ำลงอย่างชัดเจน "
            "ผลการทดสอบที่รายงานไม่มีนัยสำคัญที่ระดับ 0.05 ข้อสรุปนี้หมายถึงข้อมูลชุดนี้ยังตรวจไม่พบ "
            "ความสัมพันธ์ที่ชัดเจน ไม่ได้ยืนยันว่าไม่มีผลของพื้นที่สีเขียวโดยสิ้นเชิง"
        )

    high_mean = q2["high_green_mean_temp_celsius"]
    low_mean = q2["low_green_mean_temp_celsius"]
    group_delta = high_mean - low_mean
    if group_delta > 0:
        group_direction = f"สูงกว่า {group_delta:.2f}°C"
    elif group_delta < 0:
        group_direction = f"ต่ำกว่า {abs(group_delta):.2f}°C"
    else:
        group_direction = "เท่ากันเมื่อปัดทศนิยมสองตำแหน่ง"

    bivariate_effect = q3["regression_slope"] * 100_000
    if bivariate_effect > 0:
        bivariate_direction = "อุณหภูมิสูงขึ้นเล็กน้อย"
    elif bivariate_effect < 0:
        bivariate_direction = "อุณหภูมิลดลงเล็กน้อย"
    else:
        bivariate_direction = "ไม่มีทิศทางเพิ่มหรือลด"

    if q3_significant:
        q3_conclusion = "พบอย่างน้อยหนึ่งผลทดสอบที่มีนัยสำคัญ แต่ควรพิจารณาขนาดและทิศทางของค่าสหสัมพันธ์ร่วมด้วย"
    else:
        q3_conclusion = "ยังไม่พบความสัมพันธ์อย่างมีนัยสำคัญจากผลทดสอบทั้งสอง"

    if charts:
        chart_section = "\n".join(f"- `{chart}`" for chart in charts)
    else:
        chart_section = "ยังไม่พบไฟล์ PNG ในโฟลเดอร์กราฟที่ระบุ"

    return f"""# รายงานผลการวิเคราะห์พื้นที่สีเขียวและอุณหภูมิในกรุงเทพฯ

**วันเวลาวิเคราะห์ (UTC):** {metrics["analyzed_at_utc"]}  
**จำนวนเขตที่นำมาวิเคราะห์:** {metrics["curated_records_analyzed"]} เขต

## สรุปผล

{summary}

## Q1 — ภาพรวมอุณหภูมิ

- อุณหภูมิเฉลี่ยรวม: **{q1["bangkok_overall_mean_temp_celsius"]:.2f}°C**
- อุณหภูมิสูงสุดที่พบ: **{q1["bangkok_overall_max_temp_celsius"]:.2f}°C**
- อุณหภูมิต่ำสุดที่พบ: **{q1["bangkok_overall_min_temp_celsius"]:.2f}°C**
- ช่วงอุณหภูมิระหว่างกลางวันและกลางคืนเฉลี่ย (DTR): **{q1["mean_diurnal_temperature_range_celsius"]:.2f}°C**
- ส่วนเบี่ยงเบนมาตรฐานของอุณหภูมิเฉลี่ยระหว่างเขต: **{q1["district_temperature_std_dev"]:.2f}°C**

ค่าสรุปนี้เป็นข้อมูลรวมระดับเขต ไม่ใช่อนุกรมเวลารายชั่วโมงหรือรายวัน จึงยังใช้สรุปแนวโน้มอุณหภูมิตามเวลาไม่ได้

## Q2 — เปรียบเทียบเขตพื้นที่สีเขียวสูงและต่ำ

| กลุ่ม | จำนวนเขต | อุณหภูมิเฉลี่ย |
|---|---:|---:|
| พื้นที่สีเขียวสูง | {q2["high_green_districts_count"]} | {high_mean:.2f}°C |
| พื้นที่สีเขียวต่ำ | {q2["low_green_districts_count"]} | {low_mean:.2f}°C |

กลุ่มพื้นที่สีเขียวสูงมีอุณหภูมิเฉลี่ย **{group_direction}** เมื่อเทียบกับกลุ่มพื้นที่สีเขียวต่ำ ผล Mann–Whitney U = **{q2["mann_whitney_u"]:.2f}**, p = **{q2["p_value"]:.4f}**. {"พบ" if q2_significant else "ไม่พบ"}ความแตกต่างอย่างมีนัยสำคัญทางสถิติที่ระดับ 0.05

## Q3 — ความสัมพันธ์ระหว่างพื้นที่สีเขียวกับอุณหภูมิ

- Pearson correlation: **r = {q3["pearson_r"]:.4f}**, p = **{q3["pearson_p_value"]:.4f}**
- Spearman correlation: **ρ = {q3["spearman_rho"]:.4f}**, p = **{q3["spearman_p_value"]:.4f}**
- R² ของแบบจำลองเชิงเส้น: **{q3["r_squared"]:.4f}** หรือประมาณ **{q3["r_squared"] * 100:.2f}%**
- ผลจากความชันต่อพื้นที่สีเขียว 100,000 ตร.ม.: **{bivariate_effect:+.4f}°C** ({bivariate_direction})

{q3_conclusion} ค่าความชันเป็นบวกหมายถึงทิศทางอุณหภูมิสูงขึ้นเล็กน้อย ไม่ใช่การเย็นลง แม้ชื่อ field ใน JSON จะใช้คำว่า `cooling_effect`

## วิเคราะห์โดยควบคุมระยะจากแม่น้ำ

- R² = **{multi["r_squared"]:.4f}**, Adjusted R² = **{multi["r_squared_adj"]:.4f}**
- p-value ของแบบจำลองโดยรวม = **{multi["f_p_value"]:.4f}**
- พื้นที่สีเขียว: β = **{multi["beta_green_space"]:.6e}°C/ตร.ม.**, p = **{multi["p_value_green_space"]:.4f}**
- ระยะจากแม่น้ำ: β = **{multi["beta_river_distance"]:.6e}°C/เมตร**, p = **{multi["p_value_river_distance"]:.4f}**
- ผลของพื้นที่สีเขียวต่อ 100,000 ตร.ม. หลังควบคุมระยะจากแม่น้ำ: **{multi["cooling_effect_per_100k_sqm_controlled_celsius"]:+.4f}°C**

ผล p-value ของแบบจำลองโดยรวมคือ **{"มี" if multi["f_p_value"] < 0.05 else "ไม่มี"}**นัยสำคัญที่ระดับ 0.05; พื้นที่สีเขียว **{"มี" if multi["p_value_green_space"] < 0.05 else "ไม่มี"}**นัยสำคัญ และระยะจากแม่น้ำ **{"มี" if multi["p_value_river_distance"] < 0.05 else "ไม่มี"}**นัยสำคัญ

## กราฟ

{chart_section}

## ข้อจำกัดในการตีความ

1. ข้อมูลระดับเขตเป็นค่าสรุปรวม จึงไม่ตอบแนวโน้มรายชั่วโมงหรือรายวันตามคำถาม Q1
2. สหสัมพันธ์และแบบจำลองไม่พิสูจน์เหตุและผล และแบบจำลองควบคุมเพียงระยะจากแม่น้ำ ยังอาจมีปัจจัยอื่น เช่น ความหนาแน่นอาคารและการจราจร
3. p-value ในผลลัพธ์มาจากการประมาณแบบปกติในโค้ดปัจจุบัน ควรตรวจสอบด้วยวิธีทดสอบมาตรฐานก่อนใช้อ้างอิงเชิงวิชาการ
4. การมีนัยสำคัญทางสถิติไม่ได้พิสูจน์เหตุและผล และผลที่ไม่มีนัยสำคัญก็ไม่ได้พิสูจน์ว่าไม่มีผลโดยสิ้นเชิง
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a Thai report from research metrics.")
    parser.add_argument("--metrics", type=Path, default=Path("reports/research_metrics.json"))
    parser.add_argument("--output", type=Path, default=Path("reports/research_report.md"))
    parser.add_argument("--charts-dir", type=Path, default=Path("reports/visualizations"))
    args = parser.parse_args()

    metrics = json.loads(args.metrics.read_text(encoding="utf-8"))
    charts = sorted(path.as_posix() for path in args.charts_dir.glob("*.png"))
    report = render_report(metrics, charts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Research report written to {args.output}")


if __name__ == "__main__":
    main()
