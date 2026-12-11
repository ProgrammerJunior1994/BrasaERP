import { createContext, useContext, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import {
    apiRequest,
    authenticate,
    authUserSchema,
    createdOrderSchema,
    clearAccessToken,
    getAccessToken,
    noContentSchema,
    orderSchema,
    orderItemSchema,
    ordersSchema,
} from "./api";
import { initialOrders, nextStatus } from "./data";

const demoOrderSchema = z.object({
    id: z.number(),
    items: z.array(orderItemSchema),
    table: z.string(),
    waiter: z.string(),
    status: z.string(),
    time: z.string(),
    paid: z.boolean(),
});
const demoOrdersSchema = z.array(demoOrderSchema);
const ERPContext = createContext(null);

async function updatePassword(currentPassword, newPassword) {
    await apiRequest("/auth/password", noContentSchema, {
        method: "PATCH",
        body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
        }),
    });
}

export function ERPProvider({ children }) {
    const [demoOrders, setDemoOrders] = useState(() => demoOrdersSchema.parse(initialOrders));
    const [user, setUser] = useState(null);
    const [authReady, setAuthReady] = useState(false);
    const [authLoadError, setAuthLoadError] = useState(null);
    const queryClient = useQueryClient();

    useEffect(() => {
        let active = true;
        const token = getAccessToken();
        if (token === null) {
            setAuthReady(true);
            return () => {
                active = false;
            };
        }
        async function loadSession() {
            try {
                const currentUser = await apiRequest("/auth/me", authUserSchema);
                if (active) {
                    setUser(currentUser);
                }
            } catch (error) {
                const sessionError = z.instanceof(Error)
                    .catch(new Error("No se pudo validar la sesión."))
                    .parse(error);
                if (active) {
                    setUser(null);
                    setAuthLoadError(sessionError);
                }
            } finally {
                if (active) {
                    setAuthReady(true);
                }
            }
        }
        void loadSession();
        return () => {
            active = false;
        };
    }, []);

    const ordersQuery = useQuery({
        queryKey: ["erp-orders", user?.id],
        enabled: user !== null,
        queryFn: async () => {
            const rows = await apiRequest("/api/orders", ordersSchema);
            return rows.map((row) => ({
                id: row.id,
                items: row.items,
                table: row.table,
                waiter: row.waiter,
                status: row.status,
                time: new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit" }).format(new Date(row.created_at)),
                paid: row.paid,
            }));
        },
        refetchInterval: 5000,
    });

    const orders = user === null ? demoOrders : (ordersQuery.data ?? []);

    async function signUp(email, password, displayName) {
        const authenticatedUser = await authenticate("/auth/register", {
            email,
            password,
            display_name: displayName,
        });
        setUser(authenticatedUser);
        setAuthLoadError(null);
        setAuthReady(true);
        await queryClient.invalidateQueries();
    }

    async function signIn(email, password) {
        const authenticatedUser = await authenticate("/auth/login", { email, password });
        setUser(authenticatedUser);
        setAuthLoadError(null);
        setAuthReady(true);
        await queryClient.invalidateQueries();
    }

    function signOut() {
        clearAccessToken();
        setUser(null);
        queryClient.clear();
    }

    async function addOrder(items, table) {
        if (!authReady) {
            throw new Error("Esperando la sesión");
        }
        if (user !== null) {
            const created = await apiRequest("/api/orders", createdOrderSchema, {
                method: "POST",
                body: JSON.stringify({ items, table }),
            });
            await queryClient.invalidateQueries({ queryKey: ["erp-orders", user.id] });
            return created.id;
        }
        const id = Math.max(1048, ...demoOrders.map((order) => order.id)) + 1;
        setDemoOrders((previous) => [
            {
                id,
                items,
                table,
                waiter: "Caja",
                status: "Pendiente",
                time: new Intl.DateTimeFormat("es-MX", { hour: "2-digit", minute: "2-digit" }).format(new Date()),
                paid: false,
            },
            ...previous,
        ]);
        return id;
    }

    async function advanceOrder(id) {
        if (user !== null) {
            await apiRequest(`/api/orders/${id}/advance`, orderSchema, { method: "POST" });
            await queryClient.invalidateQueries({ queryKey: ["erp-orders", user.id] });
            return;
        }
        setDemoOrders((previous) => previous.map((order) => order.id === id
            ? { ...order, status: z.string().parse(nextStatus(order.status)) }
            : order));
    }

    async function payOrder(id, method) {
        if (user !== null) {
            await apiRequest(`/api/orders/${id}/payment`, orderSchema, {
                method: "POST",
                body: JSON.stringify({ payment_method: method }),
            });
            await queryClient.invalidateQueries({ queryKey: ["erp-orders", user.id] });
            return;
        }
        setDemoOrders((previous) => previous.map((order) => (order.id === id ? { ...order, paid: true } : order)));
    }

    async function cancelOrder(id) {
        if (user !== null) {
            await apiRequest(`/api/orders/${id}/cancel`, orderSchema, { method: "POST" });
            await queryClient.invalidateQueries({ queryKey: ["erp-orders", user.id] });
            return;
        }
        setDemoOrders((previous) => previous.map((order) => (order.id === id ? { ...order, status: "Cancelada" } : order)));
    }

    async function updateProfile(displayName) {
        const updatedUser = await apiRequest("/auth/profile", authUserSchema, {
            method: "PATCH",
            body: JSON.stringify({ display_name: displayName }),
        });
        setUser(updatedUser);
    }

    return (
        <ERPContext.Provider value={{
            user,
            orders,
            authReady,
            authError: authLoadError ?? (ordersQuery.isError ? ordersQuery.error : null),
            signUp,
            signIn,
            signOut,
            addOrder,
            advanceOrder,
            payOrder,
            cancelOrder,
            updateProfile,
            changePassword: updatePassword,
        }}>
            {authLoadError !== null || ordersQuery.isError ? (
                <div className="fixed bottom-4 right-4 z-50 max-w-md rounded-lg border border-destructive bg-background p-4 text-sm shadow-lg" role="alert">
                    {authLoadError?.message ?? (ordersQuery.error instanceof Error ? ordersQuery.error.message : "No se pudieron cargar las comandas.")}
                </div>
            ) : null}
            {children}
        </ERPContext.Provider>
    );
}

export function useERP() {
    const store = useContext(ERPContext);
    if (store === null) {
        throw new Error("ERPProvider required");
    }
    return store;
}
