# Brasa ERP — manual de uso

## Empezar
La primera pantalla muestra una operación de ejemplo. Las ventas sin sesión se conservan únicamente mientras permanece abierta la aplicación. Para guardar comandas y pagos, abre Acceso al equipo y crea una cuenta con tu nombre, correo y contraseña de al menos ocho caracteres; la sesión se inicia automáticamente. Cada cuenta nueva abre su propio restaurante y no comparte datos de otros usuarios.

## Crear una comanda
1. Pulsa Nueva venta.
2. Elige mesa o Para llevar.
3. Busca o filtra productos y pulsa los que quieras agregar.
4. Cambia cantidades y escribe observaciones.
5. Pulsa Enviar a cocina.

## Preparación
En Cocina las comandas pasan de Pendiente a Preparando, Lista y Entregada. Bar muestra solo bebidas. En esta primera versión, cambiar el estado en cualquiera de las estaciones modifica la comanda completa.

## Cobrar
Abre Caja, elige una cuenta pendiente y pulsa Cobrar. Selecciona efectivo, tarjeta o transferencia. Con efectivo, escribe el importe recibido para calcular cambio. Confirma el pago. Tarjeta y transferencia solo registran el método: no realizan un cargo ni verifican la transferencia.

## Perfil y seguridad
Configuración permite cambiar el nombre y la contraseña y cerrar sesión. Para cambiar contraseña durante una sesión necesitas la actual. Si la olvidaste, solicita el enlace en Acceso; abre el correo para establecer la nueva.

## Inventario y clientes
Inventario permite crear, editar y desactivar productos, definir el stock mínimo
y registrar ajustes positivos o negativos con motivo. Los ajustes no pueden
dejar existencias negativas y quedan en el historial. Clientes permite crear,
buscar, editar y eliminar registros con nombre, correo, teléfono y notas.
Ambos módulos guardan datos en PostgreSQL y requieren iniciar sesión.

El backend y los scripts de creación de base de datos están en
[backend/README.md](../backend/README.md). El resto de módulos sigue siendo una
demostración y no guarda sus datos en este backend.

## Comedor, menú y reportes
Comedor permite explorar mesas y reservar de forma temporal en la demostración. Menú muestra un catálogo de ejemplo. Reportes exporta a CSV las últimas comandas disponibles (máximo 100 con sesión).

## Límites
No usar esta versión como sistema fiscal, terminal bancaria o contabilidad de producción. Los detalles pendientes están en la documentación técnica y en la pantalla Configuración.
