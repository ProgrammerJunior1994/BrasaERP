import { z } from "zod";

const API_BASE_URL = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(/\/+$/u, "");
const ACCESS_TOKEN_KEY = "brasa_access_token";

export const authUserSchema = z.object({
    id: z.uuid(),
    email: z.email(),
    display_name: z.string(),
});
export const noContentSchema = z.null();
export const messageResponseSchema = z.object({ message: z.string() });
const authResponseSchema = z.object({
    access_token: z.string(),
    user: authUserSchema,
});
const apiErrorSchema = z.object({
    detail: z.union([
        z.string(),
        z.array(z.object({ msg: z.string() })),
    ]),
});
export const orderItemSchema = z.object({
    productId: z.number(),
    name: z.string(),
    quantity: z.number().int().positive(),
    price: z.coerce.number().nonnegative(),
    note: z.string(),
});
export const orderSchema = z.object({
    id: z.number(),
    items: z.array(orderItemSchema),
    table: z.string(),
    waiter: z.string(),
    status: z.enum(["Pendiente", "Preparando", "Lista", "Entregada", "Cancelada"]),
    created_at: z.string(),
    paid: z.boolean(),
});
export const ordersSchema = z.array(orderSchema);
export const createdOrderSchema = z.object({ id: z.number() });
export const productSchema = z.object({
    id: z.number(),
    name: z.string(),
    category: z.string(),
    price: z.coerce.number(),
    stock: z.number(),
    min_stock: z.number(),
    image_index: z.number(),
    is_active: z.boolean(),
    created_at: z.string(),
    updated_at: z.string(),
});
export const productsSchema = z.array(productSchema);
export const clientSchema = z.object({
    id: z.number(),
    full_name: z.string(),
    email: z.email().nullable(),
    phone: z.string().nullable(),
    notes: z.string().nullable(),
    created_at: z.string(),
    updated_at: z.string(),
});
export const clientsSchema = z.array(clientSchema);

export function getAccessToken() {
    if (typeof window === "undefined") {
        return null;
    }
    return window.localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function saveAccessToken(token) {
    if (typeof window !== "undefined") {
        window.localStorage.setItem(ACCESS_TOKEN_KEY, token);
    }
}

export function clearAccessToken() {
    if (typeof window !== "undefined") {
        window.localStorage.removeItem(ACCESS_TOKEN_KEY);
    }
}

function parseResponse(responseText, schema) {
    try {
        return schema.parse(JSON.parse(responseText));
    } catch (error) {
        if (error instanceof SyntaxError) {
            throw new TypeError("El backend devolvió una respuesta inválida.", { cause: error });
        }
        throw error;
    }
}

export async function apiRequest(path, schema, options = {}) {
    const headers = new Headers(options.headers);
    const token = getAccessToken();
    if (token !== null) {
        headers.set("Authorization", `Bearer ${token}`);
    }
    if (options.body !== undefined) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
    const responseText = await response.text();
    if (response.status === 401 && token !== null) {
        clearAccessToken();
    }
    if (!response.ok) {
        const errorResponse = responseText.length === 0
            ? apiErrorSchema.parse({ detail: `La solicitud al backend falló (${response.status}).` })
            : parseResponse(responseText, apiErrorSchema);
        const detail = errorResponse.detail;
        const message = Array.isArray(detail)
            ? detail[0]?.msg ?? `La solicitud al backend falló (${response.status}).`
            : detail;
        throw new Error(message);
    }
    return responseText.length === 0 ? schema.parse(null) : parseResponse(responseText, schema);
}

export async function authenticate(path, credentials) {
    const result = await apiRequest(path, authResponseSchema, {
        method: "POST",
        body: JSON.stringify(credentials),
    });
    saveAccessToken(result.access_token);
    return result.user;
}
