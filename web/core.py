from __future__ import annotations
import numpy as np
import pandas as pd
from typing import *


def tu_norm(v):
    """Chuẩn Euclid tự cài đặt (có co giãn để tránh tràn số)."""
    v = np.asarray(v, dtype=np.float64).ravel()
    m = float(np.max(np.abs(v))) if v.size else 0.0
    if m == 0.0:
        return 0.0
    return m * float(np.sqrt(np.sum((v / m) ** 2)))

def giai_he_gauss_pivot(A, b):
    """Khử Gauss có chọn trụ từng phần (LU), rồi thế ngược. Không dùng np.linalg.solve."""
    A = np.array(A, dtype=np.float64)
    x = np.array(b, dtype=np.float64).copy()
    n = A.shape[0]
    for k in range(n):
        p = k + int(np.argmax(np.abs(A[k:, k])))
        if A[p, k] == 0.0:
            raise np.linalg.LinAlgError('Ma trận suy biến')
        if p != k:
            A[[k, p]] = A[[p, k]]
            x[[k, p]] = x[[p, k]]
        f = A[k + 1:, k] / A[k, k]
        A[k + 1:, k:] -= np.outer(f, A[k, k:])
        x[k + 1:] -= f * x[k]
    for k in range(n - 1, -1, -1):
        x[k] = (x[k] - A[k, k + 1:] @ x[k + 1:]) / A[k, k]
    return x

def svd_mot_phia_jacobi(X, tol=1e-15, max_sweeps=60):
    """SVD rút gọn bằng Jacobi một phía (Hestenes). Trả về U, s, Vt với s giảm dần."""
    A = np.array(X, dtype=np.float64)
    m, n = A.shape
    V = np.eye(n)
    for _ in range(max_sweeps):
        off = 0.0
        for i in range(n - 1):
            for j in range(i + 1, n):
                a = A[:, i] @ A[:, i]
                b = A[:, j] @ A[:, j]
                g = A[:, i] @ A[:, j]
                if g == 0.0:
                    continue
                off = max(off, abs(g) / np.sqrt(a * b) if a > 0 and b > 0 else 0.0)
                z = (b - a) / (2.0 * g)
                t = np.sign(z) / (abs(z) + np.sqrt(1.0 + z * z)) if z != 0 else 1.0
                c = 1.0 / np.sqrt(1.0 + t * t)
                s_ = c * t
                Ai, Aj = A[:, i].copy(), A[:, j].copy()
                A[:, i] = c * Ai - s_ * Aj
                A[:, j] = s_ * Ai + c * Aj
                Vi, Vj = V[:, i].copy(), V[:, j].copy()
                V[:, i] = c * Vi - s_ * Vj
                V[:, j] = s_ * Vi + c * Vj
        if off < tol:
            break
    s = np.sqrt(np.sum(A * A, axis=0))
    order = np.argsort(-s)
    s, A, V = s[order], A[:, order], V[:, order]
    U = np.where(s > 0, A / np.where(s > 0, s, 1.0), 0.0)
    return U, s, V.T

def sigma_max_luy_thua(X, iters=500, seed=0):
    """Giá trị suy biến lớn nhất bằng phương pháp lũy thừa trên XᵀX."""
    X = np.asarray(X, dtype=np.float64)
    v = np.random.default_rng(seed).normal(size=X.shape[1]); v /= tu_norm(v)
    lam = 0.0
    for _ in range(iters):
        w = X.T @ (X @ v); nw = tu_norm(w)
        if nw == 0: return 0.0
        v = w / nw
        if abs(nw - lam) <= 1e-15 * nw: lam = nw; break
        lam = nw
    return float(np.sqrt(lam))

def tu_cond(M):
    """Số điều kiện 2-chuẩn κ = σ_max/σ_min, tính từ SVD Jacobi tự cài đặt."""
    _, s, _ = svd_mot_phia_jacobi(M)
    return float(s[0] / s[-1]) if s[-1] > 0 else float('inf')

def tu_eigvalsh_sym(A, tol=1e-14, max_sweeps=100):
    """Trị riêng của ma trận đối xứng bằng Jacobi hai phía (tăng dần). Không dùng np.linalg.eigvalsh."""
    A = np.array(A, dtype=np.float64)
    n = A.shape[0]
    for _ in range(max_sweeps):
        off = float(np.sqrt(np.sum(np.tril(A, -1) ** 2)))
        if off <= tol * max(1.0, float(np.sqrt(np.sum(np.diag(A) ** 2)))):
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if A[p, q] == 0.0:
                    continue
                th = (A[q, q] - A[p, p]) / (2.0 * A[p, q])
                t = (1.0 if th >= 0 else -1.0) / (abs(th) + np.sqrt(1.0 + th * th))
                c = 1.0 / np.sqrt(1.0 + t * t); s_ = t * c
                Ap, Aq = A[:, p].copy(), A[:, q].copy()
                A[:, p] = c * Ap - s_ * Aq; A[:, q] = s_ * Ap + c * Aq
                Ap, Aq = A[p, :].copy(), A[q, :].copy()
                A[p, :] = c * Ap - s_ * Aq; A[q, :] = s_ * Ap + c * Aq
    return np.sort(np.diag(A))

def tu_vander(x, N):
    """Ma trận Vandermonde giảm dần số mũ (cùng quy ước np.vander)."""
    x = np.asarray(x, dtype=np.float64)
    return np.column_stack([x ** (N - 1 - k) for k in range(N)])

def householder_qr(X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Tự cài đặt phân rã QR rút gọn bằng phép biến đổi Householder."""
    X = np.asarray(X, dtype=np.float64)
    n, p = X.shape
    R = X.copy()
    Q = np.eye(n, dtype=np.float64)
    for k in range(min(n, p)):
        x = R[k:, k]
        norm_x = tu_norm(x)
        if norm_x == 0.0:
            continue
        sign = 1.0 if x[0] >= 0.0 else -1.0
        u = x.copy()
        u[0] += sign * norm_x
        norm_u = tu_norm(u)
        if norm_u == 0.0:
            continue
        v = u / norm_u
        R[k:, k:] -= 2.0 * np.outer(v, v @ R[k:, k:])
        Q[:, k:] -= 2.0 * np.outer(Q[:, k:] @ v, v)
    return Q[:, :p], R[:p, :]

def back_substitution(R: np.ndarray, b: np.ndarray, tol: float = 1e-12) -> np.ndarray:
    """Giải hệ tam giác trên R * beta = b bằng thế ngược."""
    p = R.shape[0]
    beta = np.zeros(p, dtype=np.float64)
    for i in range(p - 1, -1, -1):
        if abs(R[i, i]) <= tol:
            raise np.linalg.LinAlgError(f"Ma trận R suy biến tại dòng {i} (|R[i,i]|={abs(R[i,i]):.2e}).")
        rhs = b[i] - np.dot(R[i, i + 1 :], beta[i + 1 :])
        beta[i] = rhs / R[i, i]
    return beta

def solve_ols_qr(X: np.ndarray, y: np.ndarray, fit_intercept: bool = True, tol: float = 1e-12) -> Tuple[float, np.ndarray, str]:
    """Giải OLS bằng phân rã QR tự cài đặt; fallback sang SVD nếu thiếu hạng."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64).ravel()
    if fit_intercept:
        X_design = np.column_stack([np.ones(X.shape[0], dtype=np.float64), X])
    else:
        X_design = X.copy()

    Q, R = householder_qr(X_design)
    diag_abs = np.abs(np.diag(R))
    if np.min(diag_abs) > tol and tu_cond(R) < 1e12:
        coef_full = back_substitution(R, Q.T @ y, tol=tol)
        method = "QR (Householder)"
    else:
        # Thiếu hạng hoặc gần suy biến -> giả nghịch đảo SVD
        U, s, Vt = svd_mot_phia_jacobi(X_design)
        cutoff = tol * np.max(s) if len(s) > 0 else tol
        s_inv = np.where(s > cutoff, 1.0 / s, 0.0)
        coef_full = (Vt.T * s_inv) @ (U.T @ y)
        method = "SVD pseudoinverse (rank-deficient fallback)"

    if fit_intercept:
        return float(coef_full[0]), coef_full[1:], method
    return 0.0, coef_full, method

def solve_ols_normal_eq(X: np.ndarray, y: np.ndarray, fit_intercept: bool = True) -> Tuple[float, np.ndarray]:
    """Giải OLS bằng phương trình chuẩn X^T X beta = X^T y."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64).ravel()
    if fit_intercept:
        X_design = np.column_stack([np.ones(X.shape[0], dtype=np.float64), X])
    else:
        X_design = X.copy()
    XtX = X_design.T @ X_design
    Xty = X_design.T @ y
    coef_full = giai_he_gauss_pivot(XtX, Xty)
    if fit_intercept:
        return float(coef_full[0]), coef_full[1:]
    return 0.0, coef_full

class OLSRegressor:
    """Bộ ước lượng OLS tự cài đặt bằng QR (có fallback SVD)."""

    def __init__(self, fit_intercept: bool = True):
        self.fit_intercept = fit_intercept
        self.intercept_: float = 0.0
        self.coef_: np.ndarray = np.array([])
        self.method_: str = ""

    def fit(self, X: np.ndarray, y: np.ndarray) -> "OLSRegressor":
        self.intercept_, self.coef_, self.method_ = solve_ols_qr(X, y, fit_intercept=self.fit_intercept)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        return X @ self.coef_ + self.intercept_

class RidgeSVD:
    """Hồi quy Ridge không phạt hệ số chặn, giải toàn bộ đường nghiệm chỉ với 1 lần SVD."""

    def __init__(self, alpha: float = 1.0, fit_intercept: bool = True):
        self.alpha = float(alpha)
        self.fit_intercept = fit_intercept
        self.intercept_: float = 0.0
        self.coef_: np.ndarray = np.array([])

    @staticmethod
    def compute_path(
        X: np.ndarray,
        y: np.ndarray,
        alphas: Iterable[float],
        fit_intercept: bool = True,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Tính toàn bộ đường nghiệm theo lưới lambda chỉ bằng một lần phân rã SVD."""
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64).ravel()
        alphas_arr = np.asarray(list(alphas), dtype=np.float64)

        if fit_intercept:
            X_mean = X.mean(axis=0)
            y_mean = float(y.mean())
            Xc = X - X_mean
            yc = y - y_mean
        else:
            X_mean = np.zeros(X.shape[1], dtype=np.float64)
            y_mean = 0.0
            Xc = X
            yc = y

        # Phân rã SVD DUY NHẤT một lần: Xc = U diag(s) V^T
        U, s, Vt = svd_mot_phia_jacobi(Xc)
        Uty = U.T @ yc  # kích thước r

        coefs = np.zeros((len(alphas_arr), X.shape[1]), dtype=np.float64)
        intercepts = np.zeros(len(alphas_arr), dtype=np.float64)

        for idx, lam in enumerate(alphas_arr):
            if lam < 0:
                raise ValueError("Tham số chính quy hóa lambda phải >= 0.")
            # Hệ số lọc: s_j / (s_j^2 + lam)
            denom = s ** 2 + lam
            factors = np.where(denom > 0, s / denom, 0.0)
            beta = Vt.T @ (factors * Uty)
            coefs[idx] = beta
            intercepts[idx] = y_mean - float(X_mean @ beta) if fit_intercept else 0.0

        return intercepts, coefs

    def fit(self, X: np.ndarray, y: np.ndarray) -> "RidgeSVD":
        intercepts, coefs = self.compute_path(X, y, [self.alpha], fit_intercept=self.fit_intercept)
        self.intercept_ = float(intercepts[0])
        self.coef_ = coefs[0]
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        return X @ self.coef_ + self.intercept_

def soft_threshold(z: float, lam: float) -> float:
    """Toán tử ngưỡng mềm: sign(z) * max(|z| - lam, 0)."""
    if z > lam:
        return z - lam
    if z < -lam:
        return z + lam
    return 0.0

def _kkt_residual_elastic_net(
    Xc: np.ndarray,
    r: np.ndarray,
    beta: np.ndarray,
    l1: float,
    l2: float,
) -> float:
    """Kiểm tra điều kiện tối ưu dưới vi phân (KKT) cho bài toán:
    (1/(2n)) ||yc - Xc beta||^2 + l1 ||beta||_1 + (l2/2) ||beta||_2^2.
    """
    n = Xc.shape[0]
    grad_smooth = -(Xc.T @ r) / n + l2 * beta
    max_violation = 0.0
    for j in range(len(beta)):
        if beta[j] > 0:
            viol = abs(grad_smooth[j] + l1)
        elif beta[j] < 0:
            viol = abs(grad_smooth[j] - l1)
        else:
            viol = max(0.0, abs(grad_smooth[j]) - l1)
        if viol > max_violation:
            max_violation = float(viol)
    return max_violation

class ElasticNetCD:
    """Lasso (l1_ratio=1.0) và Elastic Net bằng hạ tọa độ, warm start, chuẩn hóa nội bộ."""

    def __init__(
        self,
        alpha: float = 1.0,
        l1_ratio: float = 1.0,
        fit_intercept: bool = True,
        normalize: bool = True,
        max_iter: int = 5000,
        tol: float = 1e-8,
    ):
        self.alpha = float(alpha)
        self.l1_ratio = float(l1_ratio)
        self.fit_intercept = fit_intercept
        self.normalize = normalize
        self.max_iter = max_iter
        self.tol = tol
        self.intercept_: float = 0.0
        self.coef_: np.ndarray = np.array([])
        self.n_iter_: int = 0
        self.kkt_violation_: float = 0.0

    @staticmethod
    def compute_path(
        X: np.ndarray,
        y: np.ndarray,
        alphas: Iterable[float],
        l1_ratio: float = 1.0,
        fit_intercept: bool = True,
        normalize: bool = True,
        max_iter: int = 5000,
        tol: float = 1e-8,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Tính đường nghiệm dọc lưới alpha giảm dần với warm start."""
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64).ravel()
        n, p = X.shape

        alphas_arr = np.asarray(list(alphas), dtype=np.float64)
        order = np.argsort(-alphas_arr)  # sắp xếp giảm dần để warm start
        alphas_sorted = alphas_arr[order]

        if fit_intercept:
            X_mean = X.mean(axis=0)
            y_mean = float(y.mean())
            Xc = X - X_mean
            yc = y - y_mean
        else:
            X_mean = np.zeros(p, dtype=np.float64)
            y_mean = 0.0
            Xc = X.copy()
            yc = y.copy()

        if normalize:
            X_scale = np.sqrt(np.mean(Xc ** 2, axis=0))
            X_scale = np.where(X_scale > 1e-12, X_scale, 1.0)
            Xs = Xc / X_scale
        else:
            X_scale = np.ones(p, dtype=np.float64)
            Xs = Xc

        col_norm_sq = np.sum(Xs ** 2, axis=0) / n
        beta = np.zeros(p, dtype=np.float64)
        r = yc.copy()  # phần dư r = yc - Xs @ beta

        coefs_sorted = np.zeros((len(alphas_sorted), p), dtype=np.float64)
        intercepts_sorted = np.zeros(len(alphas_sorted), dtype=np.float64)
        iters_sorted = np.zeros(len(alphas_sorted), dtype=int)

        for idx, alpha in enumerate(alphas_sorted):
            l1 = alpha * l1_ratio
            l2 = alpha * (1.0 - l1_ratio)
            n_it = 0
            for it in range(1, max_iter + 1):
                n_it = it
                max_delta = 0.0
                for j in range(p):
                    if col_norm_sq[j] == 0.0:
                        continue
                    old_bj = beta[j]
                    # z_j = (1/n) x_j^T (r + x_j old_bj)
                    z_j = float((Xs[:, j] @ r) / n + col_norm_sq[j] * old_bj)
                    new_bj = soft_threshold(z_j, l1) / (col_norm_sq[j] + l2)
                    if new_bj != old_bj:
                        diff = new_bj - old_bj
                        r -= Xs[:, j] * diff
                        beta[j] = new_bj
                        if abs(diff) > max_delta:
                            max_delta = abs(diff)
                # Tiêu chuẩn dừng DUY NHẤT: phần dư điều kiện tối ưu dưới vi phân (KKT) < tol.
                # (Không dùng độ lớn bước cập nhật max_delta làm tiêu chí dừng.)
                kkt = _kkt_residual_elastic_net(Xs, r, beta, l1, l2)
                if kkt < tol:
                    break
            beta_orig = beta / X_scale
            coefs_sorted[idx] = beta_orig
            intercepts_sorted[idx] = y_mean - float(X_mean @ beta_orig) if fit_intercept else 0.0
            iters_sorted[idx] = n_it

        # Trả lại đúng thứ tự alphas ban đầu
        inv_order = np.argsort(order)
        return intercepts_sorted[inv_order], coefs_sorted[inv_order], iters_sorted[inv_order]

    def fit(self, X: np.ndarray, y: np.ndarray) -> "ElasticNetCD":
        intercepts, coefs, iters = self.compute_path(
            X,
            y,
            [self.alpha],
            l1_ratio=self.l1_ratio,
            fit_intercept=self.fit_intercept,
            normalize=self.normalize,
            max_iter=self.max_iter,
            tol=self.tol,
        )
        self.intercept_ = float(intercepts[0])
        self.coef_ = coefs[0]
        self.n_iter_ = int(iters[0])
        # Tính lại phần dư KKT của nghiệm cuối (trong hệ tọa độ đã chuẩn hóa dùng khi giải)
        _X = np.asarray(X, dtype=np.float64); _y = np.asarray(y, dtype=np.float64).ravel()
        _Xc = _X - _X.mean(axis=0) if self.fit_intercept else _X
        _yc = _y - _y.mean() if self.fit_intercept else _y
        if self.normalize:
            _sc = np.sqrt(np.mean(_Xc ** 2, axis=0)); _sc = np.where(_sc > 1e-12, _sc, 1.0)
        else:
            _sc = np.ones(_X.shape[1])
        _Xs = _Xc / _sc; _bs = self.coef_ * _sc
        self.kkt_violation_ = _kkt_residual_elastic_net(
            _Xs, _yc - _Xs @ _bs, _bs, self.alpha * self.l1_ratio, self.alpha * (1.0 - self.l1_ratio))
        self.converged_ = bool(self.kkt_violation_ < self.tol * 10.0)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=np.float64)
        return X @ self.coef_ + self.intercept_

MIN_RESEARCH_OBSERVED_HOURS = 1

VN_AQI_PM25_BREAKPOINTS: List[Tuple[float, float, int, int]] = [
    (0.0, 25.0, 0, 50),
    (25.0, 50.0, 50, 100),
    (50.0, 80.0, 100, 150),
    (80.0, 150.0, 150, 200),
    (150.0, 250.0, 200, 300),
    (250.0, 350.0, 300, 400),
    (350.0, 500.0, 400, 500),
]

VN_AQI_LEVELS: List[Tuple[int, int, str]] = [
    (0, 50, "Tốt"),
    (51, 100, "Trung bình"),
    (101, 150, "Kém"),
    (151, 200, "Xấu"),
    (201, 300, "Rất xấu"),
    (301, 500, "Nguy hại"),
]

def compute_vn_aqi_pm25(pm25_ug_m3: float, is_valid_day: bool = True) -> float:
    """Tính chỉ số AQI thành phần PM2.5 theo QĐ 1459/QĐ-TCMT (làm tròn số nguyên theo quy định).
    - Trả về NaN nếu ngày không đạt chuẩn số giờ quan trắc thực (is_valid_day=False).
    - Lưu ý: Đây là AQI thành phần PM2.5, không phải VN_AQI tổng hợp đa thông số chính thức.
    """
    if not is_valid_day or pm25_ug_m3 is None or np.isnan(pm25_ug_m3):
        return float("nan")
    if pm25_ug_m3 < 0:
        raise ValueError("Nồng độ PM2.5 không thể âm.")
    if pm25_ug_m3 >= 500.0:
        return 500.0

    for bp_lo, bp_hi, i_lo, i_hi in VN_AQI_PM25_BREAKPOINTS:
        if bp_lo <= pm25_ug_m3 < bp_hi:
            raw_val = ((i_hi - i_lo) / (bp_hi - bp_lo)) * (pm25_ug_m3 - bp_lo) + i_lo
            return float(np.floor(raw_val + 0.5))      # làm tròn thành số nguyên (nửa lên), không dùng làm tròn chẵn của Python
    return 500.0

def classify_vn_aqi_level(aqi_value: float) -> str:
    """Phân loại 6 mức chất lượng không khí theo VN_AQI (trả về 'Không đủ dữ liệu' nếu NaN)."""
    if aqi_value is None or np.isnan(aqi_value):
        return "Không đủ dữ liệu"
    val = int(round(float(aqi_value)))
    if val <= 50:
        return "Tốt"
    if val <= 100:
        return "Trung bình"
    if val <= 150:
        return "Kém"
    if val <= 200:
        return "Xấu"
    if val <= 300:
        return "Rất xấu"
    return "Nguy hại"


df_daily=pd.DataFrame()

df_clean=pd.DataFrame()

df_anom=pd.DataFrame()

def _fit_standardizer(X_tr: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    mean = np.mean(X_tr, axis=0)
    std = np.std(X_tr, axis=0)
    std = np.where(std > 1e-12, std, 1.0)
    return mean, std

def _apply_standardizer(X: np.ndarray, mean: np.ndarray, std: np.ndarray) -> np.ndarray:
    return (X - mean) / std

def date_based_rolling_origin_splits(
    dates: pd.Series,
    initial_train_days: int,
    horizon_days: int,
    step_days: int,
) -> List[Tuple[np.ndarray, np.ndarray, pd.Timestamp]]:
    """Chia rolling-origin CV theo NGÀY DUY NHẤT chung cho mọi trạm.
    Đảm bảo:
    1) Không có ngày nào nằm đồng thời ở train và validation.
    2) Tại gốc dự báo origin_date = max(train_dates), chỉ giữ các mẫu huấn luyện có target_date (t+1) <= origin_date
       để đảm bảo nhãn PM2.5(t+1) đã thực sự tồn tại tại thời điểm gốc dự báo.
    """
    d_norm = pd.to_datetime(dates).dt.normalize()
    unique_dates = np.sort(d_norm.unique())
    n_u = len(unique_dates)
    splits = []
    idx = initial_train_days
    while idx + horizon_days <= n_u:
        origin_date = pd.Timestamp(unique_dates[idx - 1])
        val_end_date = pd.Timestamp(unique_dates[idx + horizon_days - 1])
        # Nhãn tại ngày t là PM2.5(t+1), nên mẫu huấn luyện tại ngày t chỉ sẵn có nhãn ở origin_date nếu t < origin_date
        tr_mask = (d_norm < origin_date).to_numpy()
        va_mask = ((d_norm >= pd.Timestamp(unique_dates[idx])) & (d_norm <= val_end_date)).to_numpy()
        tr_idx = np.where(tr_mask)[0]
        va_idx = np.where(va_mask)[0]
        if len(tr_idx) > 0 and len(va_idx) > 0:
            splits.append((tr_idx, va_idx, origin_date))
        idx += step_days
    return splits

def _d4_prepare_latest_inputs(st, feature_cols, station_id, impute_log, requested_origin=None, allow_gap=0):
    """Lấy ngày có nhãn PM2.5 cuối, chỉ dùng hàng và thống kê đến ngày này."""
    st = st.copy()
    st['date'] = pd.to_datetime(st['date']).dt.normalize()
    st = st.sort_values('date').drop_duplicates('date', keep='last')
    observed = st[st['pm25_target_observed'].notna() & st['quality_status'].eq('VALID')].copy()
    if observed.empty:
        raise ValueError('Trạm không có ngày PM2.5 hợp lệ để xác định ngày t.')
    if requested_origin is not None:
        requested_origin = pd.Timestamp(requested_origin).normalize()
        _obs_all = observed
        observed = observed.loc[observed['date'].eq(requested_origin)]
        if observed.empty:
            _prev = _obs_all.loc[_obs_all['date'] < requested_origin]
            if allow_gap and len(_prev) and (requested_origin - _prev['date'].max()).days <= allow_gap:
                # Ngày t thiếu số đo: CHỈ dùng véc-tơ đầu vào của ngày có số đo gần nhất trước t (thông tin quá khứ), gắn nhãn rõ.
                _last = _prev.sort_values('date').iloc[-1].copy(); _nga = (requested_origin - pd.Timestamp(_last['date'])).days
                _src_date = pd.Timestamp(_last['date']).date()
                _last['date'] = requested_origin; _last['target_pm25_t1'] = np.nan
                _last['target_date'] = requested_origin + pd.Timedelta(days=1)
                st = pd.concat([st.loc[st['date'].ne(requested_origin)], pd.DataFrame([_last])], ignore_index=True).sort_values('date')
                observed = st.loc[st['date'].eq(requested_origin)].copy()
                impute_log.append({'Mã trạm':int(station_id),'Ngày t':str(requested_origin.date()),'Đặc trưng':'(toàn bộ véc-tơ đầu vào)',
                                   'Giá trị thay thế':np.nan,'Cách xử lý':f'Ngày t không có số đo: dùng đầu vào của ngày có số đo gần nhất trước đó, cách {_nga} ngày (chỉ thông tin quá khứ)','Ngày nguồn':str(_src_date)})
        if observed.empty:
            raise ValueError(f'Ngay {requested_origin.date()} khong co PM2.5 hop le (không có giờ hợp lệ nào); khong tu dong doi ngay.')
    origin = pd.Timestamp(observed['date'].max())
    # Scientific boundary: the daily observation at origin must be fully closed.
    latest_closed = pd.Timestamp.now(tz='Asia/Ho_Chi_Minh').normalize().tz_localize(None) - pd.Timedelta(days=1)
    if origin > latest_closed:
        raise ValueError(f'Ngay {origin.date()} chua ket thuc theo khung VN_AQI; ngay hoan tat gan nhat la {latest_closed.date()}.')

    history = st[st['date'] <= origin].copy()  # Chặn tuyệt đối mọi hàng tương lai
    candidate = history[history['date'] == origin].iloc[-1].copy()
    if not np.isfinite(float(candidate['pm25_target_observed'])):
        raise ValueError('Ngày t không có PM2.5 thực đo hợp lệ.')
    # Tập lịch sử có nhãn t+1 *đã biết tại t*; nhãn không được vượt quá origin.
    history['target_date'] = pd.to_datetime(history['target_date']).dt.normalize()
    labels_known = history[(history['target_date'] <= origin)].dropna(
        subset=['target_pm25_t1']
    ).copy()
    training = labels_known.dropna(subset=feature_cols).copy()
    if len(training) < 30:
        raise ValueError(f'Chỉ có {len(training)} mẫu huấn luyện đầy đủ; cần ít nhất 30.')
    # Nếu cửa sổ lags/rolling có ngày thiếu, ước lượng từ lịch sử CHỈ <= ngày t.
    past_pm = history.set_index('date')['pm25_target_observed'].sort_index()
    for feature in feature_cols:
        v = candidate.get(feature, np.nan)
        if pd.notna(v) and np.isfinite(float(v)):
            continue
        substitute, method, source_date = np.nan, '', ''
        if feature.startswith('pm25_lag'):
            lag = int(feature.removeprefix('pm25_lag'))
            sought = origin - pd.Timedelta(days=lag)
            past = past_pm.loc[past_pm.index <= sought].dropna()
            # Chỉ dùng một số đo trong vòng 3 ngày trước ngày được hỏi.
            if len(past) and (sought-past.index[-1]).days <= 3:
                substitute, method, source_date = float(past.iloc[-1]), 'PM2.5 quan trắc quá khứ gần nhất (tối đa 3 ngày)', str(past.index[-1].date())
        elif feature.startswith('pm25_roll_mean_'):
            window = int(feature.removeprefix('pm25_roll_mean_'))
            past = past_pm.loc[(past_pm.index <= origin) & (past_pm.index >= origin-pd.Timedelta(days=window-1))].dropna()
            if len(past) >= max(2, window//3):
                substitute, method = float(past.mean()), f'Trung bình {len(past)}/{window} ngày thực đo trong cửa sổ quá khứ'
                source_date = str(past.index[-1].date())
        elif feature in {'temp_mean','rh_mean','precip_sum','pressure_mean','wind_speed_mean','wind_u_mean','wind_v_mean'}:
            present = history.loc[(history['date'] <= origin) & history[feature].notna(), ['date',feature]]
            if len(present) and (origin-present.iloc[-1]['date']).days <= 7:
                substitute, method = float(present.iloc[-1][feature]), 'Khí tượng lịch sử gần nhất (tối đa 7 ngày)'
                source_date = str(present.iloc[-1]['date'].date())
        if not np.isfinite(substitute):
            # Median chỉ từ dữ liệu có nhãn đã xuất hiện trước hoặc bằng ngày t.
            finite = pd.to_numeric(training[feature], errors='coerce').replace([np.inf,-np.inf],np.nan).dropna()
            if len(finite):
                substitute, method, source_date = float(finite.median()), 'Trung vị đặc trưng từ mẫu huấn luyện quá khứ', f'đến {origin.date()}'
        if not np.isfinite(substitute):
            raise ValueError(f'Không thể tạo đầu vào {feature} chỉ từ dữ liệu quá khứ.')
        candidate[feature] = substitute
        impute_log.append({'Mã trạm':int(station_id),'Ngày t':str(origin.date()),'Đặc trưng':feature,
                           'Giá trị thay thế':substitute,'Cách xử lý':method,'Ngày nguồn':source_date})
    x_next = candidate[feature_cols].to_numpy(dtype=float).reshape(1,-1)
    if not np.isfinite(x_next).all():
        raise ValueError('Một hoặc nhiều đầu vào vẫn chứa NaN/Inf.')
    return origin, training, x_next, float(candidate['pm25_target_observed'])

def _d4_reselect_lambdas_by_past_only(training, feature_cols, station_id):
    """Inner rolling CV riêng từ dữ liệu đã biết ở gốc dự báo, không tái dùng lambda từ tương lai."""
    rows = training.copy()
    rows['date'] = pd.to_datetime(rows['date']).dt.normalize()
    rows['target_date'] = pd.to_datetime(rows['target_date']).dt.normalize()
    rows = rows.sort_values('date').reset_index(drop=True)
    x = rows[feature_cols].to_numpy(dtype=float)
    y = rows['target_pm25_t1'].to_numpy(dtype=float)
    unique_days = rows['date'].nunique()
    if unique_days < 35:
        raise ValueError('Không đủ ít nhất 35 ngày cho kiểm định siêu tham số theo thời gian.')
    start = max(18, int(unique_days * 0.5))
    step = max(3, (unique_days - start) // 7)
    folds = date_based_rolling_origin_splits(rows['date'],start,step,step)
    if len(folds) < 3:
        raise ValueError(f'Không đủ 3 fold hợp lệ để chọn lambda tại gốc dự báo: {len(folds)}')
    grids = {'Ridge':np.logspace(-2,4,13), 'Lasso':np.logspace(-3,1.5,11),
             'ElasticNet':np.logspace(-3,1.5,11)}
    detail=[]
    for model,grid in grids.items():
        for alpha in grid:
            errs=[]
            for idx_tr,idx_va,origin in folds:
                # Mỗi fold chỉ được phép học mẫu đã biết NHÃN tại thời điểm origin.
                keep=rows.loc[idx_tr,'target_date'].le(origin).to_numpy()
                tr_idx=idx_tr[keep]
                if len(tr_idx)<15 or not len(idx_va):continue
                mu,sd=_fit_standardizer(x[tr_idx])
                xtr=_apply_standardizer(x[tr_idx],mu,sd)
                xva=_apply_standardizer(x[idx_va],mu,sd)
                if model=='Ridge':m=RidgeSVD(alpha=float(alpha)).fit(xtr,y[tr_idx])
                else:m=ElasticNetCD(alpha=float(alpha),l1_ratio=1.0 if model=='Lasso' else 0.5,normalize=False).fit(xtr,y[tr_idx])
                errs.append(float(np.mean((y[idx_va]-m.predict(xva))**2)))
            if errs:detail.append({'station_id':station_id,'model':model,'lambda':float(alpha),
                                   'cv_mse':float(np.mean(errs)),'n_folds':len(errs),
                                   'max_known_target_date':str(rows['target_date'].max().date())})
    score=pd.DataFrame(detail)
    wanted={'Ridge','Lasso','ElasticNet'}
    if score.empty or set(score['model'])!=wanted:raise RuntimeError('Không chọn được đầy đủ lambda cho 3 mô hình')
    scores=score.sort_values(['cv_mse','lambda']).groupby('model',sort=False).first()
    best={'ridge_lambda':float(scores.loc['Ridge','lambda']),
          'lasso_lambda':float(scores.loc['Lasso','lambda']),
          'enet_lambda':float(scores.loc['ElasticNet','lambda'])}
    return best,score