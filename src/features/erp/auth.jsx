import { useState, useEffect } from "react";
import { Link } from "@tanstack/react-router";
import { Flame, ArrowLeft, Eye, EyeOff, LogOut, Save } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { apiRequest, messageResponseSchema, noContentSchema } from "./api";
import { useERP } from "./store";
import { Heading } from "./operations";
export function Auth() {
    const [mode, setMode] = useState("login");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [name, setName] = useState("");
    const [show, setShow] = useState(false);
    const [message, setMessage] = useState("");
    const [busy, setBusy] = useState(false);
    const { user, signUp, signIn } = useERP();
    async function submit() {
        setBusy(true);
        setMessage("");
        try {
            if (mode === "forgot") {
                await apiRequest("/auth/password-reset/request", messageResponseSchema, {
                    method: "POST",
                    body: JSON.stringify({ email }),
                });
                setMessage("Revisa tu correo para restablecer tu contraseña.");
            }
            else if (mode === "signup") {
                await signUp(email, password, name);
                setMessage("Cuenta creada. Ya puedes abrir tu restaurante.");
            }
            else {
                await signIn(email, password);
                setMessage("Sesión iniciada. Ya puedes abrir tu restaurante.");
            }
        } catch (error) {
            setMessage(error instanceof Error ? error.message : "No se pudo completar la solicitud.");
        }
        finally {
            setBusy(false);
        }
    }
    return (<div className="min-h-screen flex flex-col items-center justify-center px-5 py-12">
      <Link to="/" className="flex gap-2 items-center mb-8">
        <span className="brand-mark">
          <Flame />
        </span>
        <strong className="text-3xl">
          brasa<span className="text-primary">.</span>
        </strong>
      </Link>
      <div className="panel p-8 w-full max-w-md">
        <h1 className="text-2xl font-bold">
          {user === null
            ? mode === "signup"
                ? "Crea tu cuenta"
                : mode === "forgot"
                    ? "Recuperar contraseña"
                    : "Bienvenido de nuevo"
            : "Tu restaurante está listo"}
        </h1>
        <p className="text-muted-foreground text-sm mt-2 mb-6">
          {user === null ? "Brasa ERP · Acceso al restaurante" : user.email}
        </p>
        {user === null ? (<form onSubmit={(event) => {
                event.preventDefault();
                void submit();
            }} className="space-y-4">
            {mode === "signup" ? (<label className="block text-xs font-semibold">
                Nombre
                <input className="form-input mt-2" required autoComplete="name" value={name} onChange={(event) => {
                    setName(event.target.value);
                }}/>
              </label>) : null}
            <label className="block text-xs font-semibold">
              Correo electrónico
              <input className="form-input mt-2" required type="email" autoComplete="email" value={email} onChange={(event) => {
                setEmail(event.target.value);
            }}/>
            </label>
            {mode === "forgot" ? null : (<label className="block text-xs font-semibold">
                Contraseña
                <div className="relative mt-2">
                  <input className="form-input pr-12" type={show ? "text" : "password"} minLength={8} required autoComplete={mode === "signup" ? "new-password" : "current-password"} value={password} onChange={(event) => {
                    setPassword(event.target.value);
                }}/>
                  <Button variant="ghost" size="icon" className="absolute right-1 top-0.5" type="button" aria-label="Mostrar contraseña" onClick={() => {
                    setShow(!show);
                }}>
                    {show ? <EyeOff /> : <Eye />}
                  </Button>
                </div>
              </label>)}
            <Button className="w-full" disabled={busy}>
              {busy
                ? "Un momento..."
                : mode === "signup"
                    ? "Crear cuenta"
                    : mode === "forgot"
                        ? "Enviar enlace"
                        : "Iniciar sesión"}
            </Button>
            {mode === "login" ? (<Button className="w-full text-xs" variant="link" type="button" onClick={() => {
                    setMode("forgot");
                }}>
                ¿Olvidaste tu contraseña?
              </Button>) : null}
            <div className="text-center text-xs text-muted-foreground">
              {mode === "login" ? "¿Es tu primera vez?" : "¿Ya tienes una cuenta?"}
              <Button type="button" variant="link" size="sm" onClick={() => {
                setMode(mode === "login" ? "signup" : "login");
                setMessage("");
            }}>
                {mode === "login" ? "Crear cuenta" : "Iniciar sesión"}
              </Button>
            </div>
          </form>) : (<Button asChild className="w-full">
            <Link to="/">Abrir mi restaurante</Link>
          </Button>)}
        {message === "" ? null : (<p role="status" className="bg-muted rounded-md p-3 text-xs mt-4">
            {message}
          </p>)}
      </div>
      <Link to="/" className="flex gap-2 mt-6 text-muted-foreground text-xs">
        <ArrowLeft size={14}/>
        Volver a la demostración
      </Link>
    </div>);
}
export function ResetPassword() {
    const [token, setToken] = useState("");
    const [password, setPassword] = useState("");
    const [message, setMessage] = useState("");
    useEffect(() => {
        setToken(new URLSearchParams(window.location.search).get("token") ?? "");
    }, []);
    async function reset() {
        try {
            await apiRequest("/auth/password-reset/confirm", noContentSchema, {
                method: "POST",
                body: JSON.stringify({ token, new_password: password }),
            });
            setMessage("Contraseña actualizada.");
        } catch (error) {
            setMessage(error instanceof Error ? error.message : "No se pudo actualizar la contraseña.");
        }
    }
    return (<div className="min-h-screen flex items-center justify-center p-5">
      <section className="panel p-8 max-w-md w-full">
        <h1 className="text-xl font-bold mb-4">Restablecer contraseña</h1>
        {token === "" ? (<p className="text-muted-foreground mb-4">
            Abre el enlace de recuperación que recibiste por correo.
          </p>) : (<form onSubmit={(event) => {
                event.preventDefault();
                void reset();
            }}>
            <label className="text-xs">
              Nueva contraseña
              <input className="form-input mt-2 mb-5" type="password" minLength={8} required value={password} onChange={(event) => {
                setPassword(event.target.value);
            }}/>
            </label>
            <Button className="w-full">Guardar contraseña</Button>
          </form>)}
        {message === "" ? null : (<p role="status" className="mt-4">
            {message}
          </p>)}
        <Button variant="link" asChild>
          <Link to="/auth">Volver al acceso</Link>
        </Button>
      </section>
    </div>);
}
export function Settings() {
    const { user, signOut, updateProfile, changePassword: updatePassword } = useERP();
    const [name, setName] = useState("");
    const [current, setCurrent] = useState("");
    const [password, setPassword] = useState("");
    useEffect(() => {
        if (user === null) {
            return;
        }
        setName(user.display_name);
    }, [user]);
    async function save() {
        if (user === null) {
            return;
        }
        try {
            await updateProfile(name);
        } catch (error) {
            toast.error(error instanceof Error ? error.message : "No se pudo guardar el perfil");
            return;
        }
        toast.success("Perfil guardado");
    }
    async function changePassword() {
        try {
            await updatePassword(current, password);
        } catch (error) {
            toast.error(error instanceof Error ? error.message : "No se pudo actualizar la contraseña");
            return;
        }
        setCurrent("");
        setPassword("");
        toast.success("Contraseña actualizada");
    }
    return (<>
      <Heading title="Configuración" subtitle="Tu perfil y la seguridad de tu restaurante."/>
      {user === null ? (<div className="panel p-8">
          <h2 className="panel-title">Estás en modo demostración</h2>
          <p className="text-muted-foreground mt-3 mb-5">
            Inicia sesión para guardar comandas, pagos y tu perfil personal.
          </p>
          <Button asChild>
            <Link to="/auth">
              Iniciar sesión
              <ArrowLeft />
            </Link>
          </Button>
        </div>) : (<div className="grid md:grid-cols-2 gap-6">
          <section className="panel p-6">
            <h2 className="panel-title mb-6">Perfil personal</h2>
            <label className="text-xs">
              Nombre para mostrar
              <input className="form-input mt-2 mb-5" value={name} onChange={(event) => {
                setName(event.target.value);
            }}/>
            </label>
            <p className="text-xs text-muted-foreground mb-5">{user.email}</p>
            <Button onClick={() => {
                void save();
            }}>
              <Save />
              Guardar perfil
            </Button>
            <Button variant="outline" className="ml-3" onClick={() => {
                signOut();
            }}>
              <LogOut />
              Salir
            </Button>
          </section>
          <section className="panel p-6">
            <h2 className="panel-title mb-6">Cambiar contraseña</h2>
            <form onSubmit={(event) => {
                event.preventDefault();
                void changePassword();
            }}>
              <label className="text-xs">
                Contraseña actual
                <input type="password" className="form-input mt-2 mb-4" required value={current} onChange={(event) => {
                setCurrent(event.target.value);
            }}/>
              </label>
              <label className="text-xs">
                Nueva contraseña
                <input type="password" minLength={8} className="form-input mt-2 mb-4" required value={password} onChange={(event) => {
                setPassword(event.target.value);
            }}/>
              </label>
              <Button>
                <Save />
                Actualizar contraseña
              </Button>
            </form>
          </section>
        </div>)}
      <section className="mt-8 border-t pt-6">
        <h2 className="font-semibold">Brasa ERP · Estado de implementación</h2>
        <p className="text-xs text-muted-foreground mt-3 max-w-2xl">
          Comandas, preparación y registros de pago guardados con sesión activa. Mesas, catálogo,
          inventario y estadísticas del tablero utilizan datos de demostración. Facturación fiscal,
          pagos bancarios, administración de equipos y sucursales requieren configuración e
          implementación adicional.
        </p>
      </section>
    </>);
}
