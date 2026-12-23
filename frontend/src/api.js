export const getToken = () => sessionStorage.getItem("token");
export const setToken = (t) => (t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"));

export async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  if (getToken()) headers.Authorization = `Token ${getToken()}`;
  const res = await fetch(`/api/${path}/`, {
    method: body ? "POST" : "GET",
    headers,
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const error = new Error([].concat(data.detail || "Something went wrong.").join(" "));
    error.status = res.status;
    throw error;
  }
  return data;
}

export const when = (iso) =>
  new Date(iso).toLocaleString("en-IN", {
    day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata",
  });
