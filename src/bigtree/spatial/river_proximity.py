from shapely.geometry import LineString
import geopandas as gpd

CHAO_PHRAYA_WGS84_COORDS = [
    (100.5283, 13.8242),  # 1. ทิศเหนือสุด เขตบางซื่อ (รอยต่อสะพานพระราม 7)
    (100.5186, 13.8048),  # 2. สะพานพระราม 6 / เขตบางพลัด
    (100.5052, 13.7915),  # 3. รัฐสภาใหม่ / เขตดุสิต
    (100.4958, 13.7721),  # 4. สะพานพระราม 8
    (100.4912, 13.7534),  # 5. ท่าพระจันทร์ / วัดพระแก้ว / เขตพระนคร
    (100.4947, 13.7389),  # 6. ปากคลองตลาด / สะพานพุทธ
    (100.5113, 13.7225),  # 7. บางรัก / สาทร (สะพานตากสิน)
    (100.5011, 13.7032),  # 8. เอเชียทีค / เขตบางคอแหลม
    (100.4878, 13.6814),  # 9. สะพานพระราม 9 (ฝั่งเขตราษฎร์บูรณะ)
    (100.5215, 13.6741),  # 10. คุ้งน้ำบางกระเจ้าฝั่งตะวันตก (เขตราษฎร์บูรณะ)
    (100.5367, 13.6595),  # 11. สะพานภูมิพล 1 / 2 (ฝั่งเขตยานนาวา)
    (100.5742, 13.6652)   # 12. ทิศใต้สุด เขตบางนา (รอยต่อจังหวัดสมุทรปราการ)
]

def calculate_chao_phraya_distance(
    districts_gdf: gpd.GeoDataFrame,
    projected_crs: str = "EPSG:32647"
) -> gpd.GeoDataFrame:
    """
    calculate shortest distrace from district from river (in meters)
    """

    if districts_gdf.empty:
        raise ValueError("Cannot calculate river distance for an empty GeoDataFrame")

    river_geom = LineString(CHAO_PHRAYA_WGS84_COORDS)
    river_series = gpd.GeoSeries([river_geom], crs="EPSG:4326").to_crs(projected_crs)
    river_line_projected = river_series.iloc[0]
    
    districts_projected = districts_gdf.to_crs(projected_crs)

    distances = districts_projected.geometry.distance(river_line_projected)
    
    res = districts_gdf.copy()
    res["distance_to_chao_phraya_m"] = distances.round(2)
    return res

