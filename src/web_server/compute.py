"""隔离计算进程。只接收冻结的业务数据和参数。"""

import json
import math
import sys
from collections.abc import Iterable
from decimal import Decimal, localcontext
from itertools import pairwise
from typing import Any


def miner_damage(
    cycles: Iterable[tuple[float, float]], material: dict[str, Any], slope: int
) -> float:
    """在十进制域完成单位换算与损伤求和，禁止正损伤在转回浮点时消失。"""

    def positive(value: object) -> Decimal:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError("材料参数及雨流循环须为数值")
        number = Decimal(str(value))
        if not number.is_finite() or number <= 0:
            raise ValueError("材料参数及雨流循环须为有限正数")
        return number

    if slope not in (3, 4, 5) or material.get("slope") != slope:
        raise ValueError("材料曲线斜率与算法参数不匹配")
    with localcontext() as context:
        context.prec = 50
        moment = positive(material.get("section_modulus_m3"))
        strength = positive(material.get("reference_mpa"))
        reference = positive(material.get("reference_cycles"))
        scale = 1000 * moment * strength
        total = sum((positive(n) * (positive(a) / scale) ** slope for a, n in cycles), Decimal(0))
        damage = float(total / reference)
    if not math.isfinite(damage) or damage <= 0:
        raise ValueError("疲劳损伤超出可表示范围")
    return damage


def validate_damage(job: dict[str, Any], result: dict[str, Any]) -> None:
    """从冻结载荷提取完整及半循环，独立核对计算进程返回的谱和损伤。"""
    if job["method"] != "fatigue":
        return
    import rainflow

    rows = sorted(job["series"]["samples"], key=lambda row: row["time"])
    loads = [float(row["load"]) for row in rows]
    if (
        job["selection"]["signal"] != "load"
        or len(rows) < 8
        or not all(map(math.isfinite, loads))
        or any(b["time"] - a["time"] != 1 for a, b in pairwise(rows))
    ):
        raise ValueError("冻结载荷样本不完整")
    cycles: dict[float, float] = {}
    for amplitude, _, count, _, _ in rainflow.extract_cycles(loads):
        if amplitude > 0:
            cycles[amplitude] = cycles.get(amplitude, 0.0) + count
    expected = [[amplitude, cycles[amplitude]] for amplitude in sorted(cycles)]
    (spectrum,) = result["series"]
    if (
        not expected
        or spectrum["name"] != "雨流循环"
        or spectrum["kind"] != "bar"
        or spectrum["data"] != expected
        or any(type(value) not in (int, float) for pair in spectrum["data"] for value in pair)
    ):
        raise ValueError("雨流循环谱与冻结载荷不一致")
    material = job.get("material") or {}
    metrics = [["样本数", str(len(rows))]]
    if material and material.get("slope") == job["parameter"]:
        damage = miner_damage(cycles.items(), material, job["parameter"])
        metrics.append(["Miner 损伤", f"{damage:.6g}"])
    if result["metrics"] != metrics:
        raise ValueError("疲劳指标与冻结载荷不一致")


def analyze(job: dict[str, Any]) -> dict[str, Any]:
    """在生成图表或格式化指标前拒绝溢出及无效浮点运算。"""
    import numpy as np

    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return _analyze(job)
    except ArithmeticError as exc:
        raise ValueError("计算超出数值范围") from exc


def _analyze(job: dict[str, Any]) -> dict[str, Any]:
    import numpy as np

    method = job["method"]
    selection = job["selection"]
    param = job["parameter"]
    rows = job["series"]["samples"]
    field = selection["signal"]
    unit = "kW" if field == "power" else "kN·m"
    t = np.array([x["time"] for x in rows])
    y = np.array([x[field] for x in rows], dtype=float)
    wind = np.array([x["wind"] for x in rows], dtype=float)
    regime = np.array([x["regime"] for x in rows])
    if len(t) < 8 or not np.all(np.diff(t) == 1) or not np.isfinite(y).all():
        raise ValueError("样本不足、缺失或间隔不一致")
    if not np.isfinite(wind).all() or not np.isfinite(t).all():
        raise ValueError("时间或风速包含非有限值")
    if method != "time" and np.ptp(y) == 0:
        raise ValueError("常量序列不适用")
    result = {
        "x": "时间（UTC 秒）",
        "y": unit,
        "caption": job["series"]["source"],
        "metrics": [["样本数", str(len(y))]],
        "series": [],
    }

    def line(name: str, x: Any, z: Any, kind: str = "line") -> None:
        result["series"].append(
            {"name": name, "kind": kind, "data": np.column_stack([x, z]).tolist()}
        )

    def metric(name: str, value: float) -> None:
        if not math.isfinite(value):
            raise ValueError(f"{name}超出可计算范围")
        result["metrics"].append([name, f"{value:.6g}"])

    if method == "time":
        line(field, t, y)
        metric("最大值", y.max())
        metric("最小值", y.min())
    elif method in {"spectrum", "spectrogram"}:
        from scipy.signal import spectrogram, welch

        options = {
            "fs": 1.0,
            "window": "hann",
            "nperseg": param,
            "noverlap": param // 2,
            "detrend": "constant",
        }
        result.update(
            x="频率（Hz）", y=unit + "²/Hz", caption=f"采样率 1 Hz，Hann 窗 {param} 点，重叠 50%"
        )
        if method == "spectrum":
            freq, power = welch(y, **options)
            line("Welch", freq, power)
        else:
            freq, times, power = spectrogram(y, **options)
            result.update(
                x="时间（UTC 秒）",
                y="频率（Hz）",
                heat={
                    "x": (t[0] + times).tolist(),
                    "y": freq.tolist(),
                    "points": [
                        [i, j, float(power[j, i])]
                        for i in range(len(times))
                        for j in range(len(freq))
                    ],
                },
            )
    elif method == "stats":
        counts, bounds = np.histogram(y, bins=param)
        line("频数", (bounds[:-1] + bounds[1:]) / 2, counts, "bar")
        result.update(x=unit, y="频数")
        for percentile in (5, 50, 95):
            metric("P" + str(percentile), np.percentile(y, percentile))
        metric("标准差", y.std())
    elif method == "association":
        from scipy.stats import pearsonr

        shifts = np.arange(-param, param + 1)
        pairs = [
            (wind[:-k], y[k:]) if k > 0 else (wind[-k:], y[:k]) if k < 0 else (wind, y)
            for k in shifts
        ]
        if any(not np.ptp(a) or not np.ptp(b) for a, b in pairs):
            raise ValueError("常量窗口无法计算相关系数")
        coef = [pearsonr(a, b).statistic for a, b in pairs]
        result.update(x="风速领先秒数", y="Pearson r", caption="相关性仅供排查，不能据此推断因果")
        line("滞后相关", shifts, coef)
        metric("最大绝对相关对应滞后", shifts[np.argmax(np.abs(coef))])
    elif method in {"identify", "regress", "classify"}:
        from numpy.typing import NDArray
        from sklearn.linear_model import LinearRegression, LogisticRegression
        from sklearn.metrics import confusion_matrix

        predicted: NDArray[np.float64] | NDArray[np.int64]
        cut = int(len(t) * 0.7)
        x = wind[:, None]
        labels = y
        if method == "identify":
            import statsmodels.api as sm

            x = sm.add_constant(np.column_stack((y[:-1], wind[:-1])), has_constant="add")
            if np.linalg.matrix_rank(x[: cut - 1]) < 3:
                raise ValueError("训练段无法辨识一阶模型")
            fitted = sm.OLS(y[1:cut], x[: cut - 1]).fit()
            predicted = fitted.predict(x[cut - 1 :])
            for name, value in zip(("截距", "AR(1)", "输入滞后 1"), fitted.params, strict=True):
                metric(name, value)
        elif method == "regress":
            predicted = LinearRegression().fit(x[:cut], y[:cut]).predict(x[cut:])
        else:
            labels = (regime == 2).astype(int)
            if len(set(labels[:cut])) < 2:
                raise ValueError("训练段缺少类别")
            predicted = LogisticRegression().fit(x[:cut], labels[:cut]).predict(x[cut:])
            matrix = confusion_matrix(labels[cut:], predicted, labels=[0, 1])
            result["metrics"].append(["混淆矩阵", str(matrix.tolist())])
            result["y"] = "类别"
        result["caption"] = "前 70% 拟合，末 30% 顺序验证"
        line("实际", t[cut:], labels[cut:])
        line("预测", t[cut:], predicted)
        metric("验证 RMSE", np.mean((labels[cut:] - predicted) ** 2) ** 0.5)
    elif method == "cluster":
        from sklearn.cluster import KMeans
        from sklearn.decomposition import PCA
        from sklearn.preprocessing import StandardScaler

        features = StandardScaler().fit_transform(np.column_stack([wind, y]))
        if len(np.unique(features, axis=0)) < param:
            raise ValueError("有效样本种类少于簇数")
        pca = PCA(n_components=2)
        points = pca.fit_transform(features)
        labels = KMeans(n_clusters=param, n_init=10, random_state=0).fit_predict(points)
        result.update(x="PC1", y="PC2")
        for i in range(param):
            line(f"组 {i+1}", points[labels == i, 0], points[labels == i, 1], "scatter")
        metric("第一主成分解释率", pca.explained_variance_ratio_[0])
        metric("簇数", param)
    elif method in {"anomaly", "bias", "compare"}:
        if method == "bias":
            if field != "power":
                raise ValueError("模型基线只适用于功率")
            residual = y - np.array([item["model"] for item in rows])
        elif method == "compare":
            other = job["series"].get("comparison", [])
            if [x["time"] for x in other] != t.tolist():
                raise ValueError("对照设备时标未对齐")
            matches = np.array([x["regime"] for x in other]) == regime
            if not matches.any():
                raise ValueError("无相同工况")
            residual = (y - np.array([x[field] for x in other]))[matches]
            t = t[matches]
        else:
            residual = y - np.median(y)
            scale = 1.4826 * np.median(np.abs(residual))
            if scale <= 0:
                raise ValueError("稳健尺度为零")
            mask = np.abs(residual) > param * scale
            metric("异常点数", mask.sum())
            line("异常", t[mask], residual[mask], "scatter")
        line("残差", t, residual, "scatter")
        metric("均方根", np.mean(residual**2) ** 0.5)
    elif method in {"load", "fatigue"}:
        import rainflow

        if field != "load":
            raise ValueError("请选择载荷通道")
        mask = regime == param - 1 if method == "load" and param else np.ones(len(y), dtype=bool)
        edges = np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)
        cycles: dict[float, float] = {}
        for start, end in edges:
            for amplitude, count in rainflow.count_cycles(y[start:end]):
                if amplitude > 0:
                    cycles[amplitude] = cycles.get(amplitude, 0) + count
        if not cycles:
            raise ValueError("无有效循环")
        line("雨流循环", sorted(cycles), [cycles[a] for a in sorted(cycles)], "bar")
        result.update(x="载荷范围（kN·m）", y="循环数")
        if method == "fatigue":
            material = job.get("material", {})
            if material and material.get("slope") == param:
                metric("Miner 损伤", miner_damage(cycles.items(), material, param))
            else:
                result["caption"] = "缺少适用的材料参数，仅显示循环谱"
    else:
        raise ValueError("不支持的算法")
    return result


if __name__ == "__main__":
    try:
        import pyarrow as pa

        batch = pa.ipc.open_stream(sys.stdin.buffer).read_all()
        metadata = batch.schema.metadata
        if not metadata or b"parameters" not in metadata:
            raise ValueError("缺少分析参数")
        params = json.loads(metadata[b"parameters"])
        params["series"] = {"source": params.pop("source")}
        for record in batch.to_pylist():
            params["series"].setdefault(record.pop("source"), []).append(record)
        print(json.dumps(analyze(params), allow_nan=False))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
