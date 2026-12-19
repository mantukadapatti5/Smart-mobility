import axios, { AxiosError } from "axios";
const http = axios.create({ timeout: 10000 });
export async function api(url: string, token = "", body?: object, method = body ? "POST" : "GET"): Promise<any> {
  try {
    return (await http.request({ url, method, data: body, headers: { Authorization: "Bearer " + token } })).data;
  } catch (e) {
    const err = e as AxiosError<{ detail?: unknown }>;
    if (err.response?.status === 401 && token) { sessionStorage.removeItem("session"); location.assign("/" + location.pathname.split("/")[1]); }
    const detail = err.response?.data?.detail;
    throw new Error(typeof detail === "string" ? detail : "Request failed. Check the form and the backend.");
  }
}
