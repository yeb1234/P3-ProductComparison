/**
 * 后端 API 调用服务
 */

const API_BASE = "/api";

/**
 * 发送聊天消息（产品对比请求）
 */
export async function sendChat(message, options = {}) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 10 * 60 * 1000); // 10 分钟超时
  try {
    const res = await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        force_refresh: Boolean(options.forceRefresh),
      }),
      signal: controller.signal,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `请求失败: ${res.status}`);
    }
    return res.json();
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * 查询所有产品
 */
export async function listProducts(brand, category) {
  const params = new URLSearchParams();
  if (brand) params.set("brand", brand);
  if (category) params.set("category", category);
  const res = await fetch(`${API_BASE}/products?${params}`);
  return res.json();
}

/**
 * 搜索产品
 */
export async function searchProducts(query) {
  const res = await fetch(`${API_BASE}/products/search?q=${encodeURIComponent(query)}`);
  return res.json();
}

/**
 * 查询单个产品
 */
export async function getProduct(name) {
  const res = await fetch(`${API_BASE}/products/${encodeURIComponent(name)}`);
  if (!res.ok) throw new Error("未找到产品");
  return res.json();
}

/**
 * 查询跑分
 */
export async function getBenchmark(name) {
  const res = await fetch(`${API_BASE}/benchmark/${encodeURIComponent(name)}`);
  if (!res.ok) throw new Error("未找到产品");
  return res.json();
}

/**
 * 更新产品的单个字段（手动纠正）
 */
export async function updateProductField(productName, field, value) {
  const res = await fetch(`${API_BASE}/products/${encodeURIComponent(productName)}/field`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ field, value }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `更新失败: ${res.status}`);
  }
  return res.json();
}

/**
 * LLM 重新搜索修正单个字段
 */
export async function refineProductField(productName, field) {
  const res = await fetch(`${API_BASE}/products/${encodeURIComponent(productName)}/refine`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ field, value: "" }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `修正失败: ${res.status}`);
  }
  return res.json();
}

/**
 * 查询对比历史
 */
export async function getComparisonHistory(limit = 20) {
  const res = await fetch(`${API_BASE}/comparisons?limit=${limit}`);
  return res.json();
}
