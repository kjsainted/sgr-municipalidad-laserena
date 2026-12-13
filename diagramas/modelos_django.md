# Modelo vigente de Django · 13 de diciembre de 2026

Generado a partir de los modelos de esta entrega. Las clases abstractas no crean tablas. User es el usuario estándar de Django. Los archivos se almacenan como rutas varchar; el contenido está en almacenamiento privado. La versión SVG se genera desde el mismo esquema, con Graphviz.

```mermaid
erDiagram
    Perfil {
        bigint id PK
        bigint user FK
        bigint delegacion FK
        varchar cargo_sgr
        varchar rut
        varchar foto
        varchar telefono
    }
    Secuencia {
        bigint id PK
        varchar prefijo
        bigint valor
    }
    Delegacion {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
        varchar direccion
        varchar comuna
    }
    TipoAtencion {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
    }
    SubAtencion {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        bigint tipo FK
    }
    ItemMeta {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        varchar unidad_medida
        varchar cargo_sgr
        int meta_cantidad
        decimal ponderador
        varchar indicador
    }
    Atencion {
        bigint id PK
        varchar folio
        varchar folio_anterior
        bigint delegacion FK
        bigint tipo FK
        bigint subatencion FK
        bigint cliente FK
        bigint responsable FK
        varchar solicitante_rut
        varchar solicitante_nombre
        varchar solicitante_email
        varchar consulta_codigo_hash
        datetime consulta_enviado_at
        text descripcion
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
    }
    Organizacion {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar estado
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        varchar nombre
        varchar familia
        varchar subfamilia
        varchar domicilio
        int socios_activos
        date fecha_constitucion
        varchar registro_pj
        date fecha_inscripcion
        varchar registro_directiva
        boolean verificada
    }
    GestionTubo {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        varchar estado
        date fecha_solicitud
        varchar solicitante
        varchar solicitante_rut
        varchar solicitante_telefono
        bigint solicitante_funcionario FK
        varchar solicitante_cargo
        varchar territorio
        varchar origen
        bigint responsable FK
        date fecha_compromiso
        varchar apoyo
        text observaciones
        bigint atencion FK
        bigint organizacion FK
    }
    CasoSocial {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        varchar nombre
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        varchar estado
        bigint responsable FK
        date fecha_ingreso
        bigint tipo FK
        bigint subatencion FK
        varchar usuario_rut
        varchar usuario_telefono
        boolean requiere_visita
        date fecha_programada_visita
        int devoluciones
        bigint gestion_tubo FK
    }
    ActividadSGR {
        bigint id PK
        bigint delegacion FK
        bigint responsable FK
        bigint item FK
        varchar cargo
        date fecha
        text descripcion
        varchar accion
        varchar derivado_a
        varchar tipo_gestion
        varchar solicitante_nombre
        varchar solicitante_telefono
        boolean solicitante_delegado
        boolean es_accion
        boolean felicitacion
        varchar respaldo_formal
        bigint informado_por FK
        datetime created_at
        bigint gestion_tubo FK
        bigint caso FK
        boolean imagen_verificacion
        varchar verificacion
        varchar verificacion_motivo
        bigint verificado_por FK
        datetime verificado_en
    }
    AusenciaSGR {
        bigint id PK
        bigint delegacion FK
        bigint responsable FK
        date desde
        date hasta
        varchar motivo
        bigint registrado_por FK
    }
    ReclamoSGR {
        bigint id PK
        bigint delegacion FK
        bigint responsable FK
        date fecha
        varchar usuario_nombre
        varchar contacto
        varchar ubicacion
        text situacion
        varchar medio_escrito
        varchar informado_a
        bigint registrado_por FK
        datetime created_at
    }
    MetaFuncionario {
        bigint id PK
        bigint item FK
        bigint funcionario FK
        int meta_cantidad
        decimal ponderador
        bigint actualizado_por FK
        datetime updated_at
    }
    Carta {
        bigint id PK
        varchar codigo
        varchar codigo_anterior
        datetime created_at
        datetime updated_at
        datetime deleted_at
        bigint delegacion FK
        text descripcion
        varchar nombre
        date fecha
        varchar numero_ingreso
        varchar para
        varchar remite
        varchar telefono
        date fecha_actividad
        bigint encargado FK
        varchar estado
        text pronunciamiento
        varchar derivada_a
        text observacion
    }
    HistorialEstado {
        bigint id PK
        bigint gestion_tubo FK
        bigint carta FK
        varchar estado_anterior
        varchar estado_nuevo
        bigint autor FK
        datetime fecha
        date fecha_objetivo
        text observacion
    }
    Evidencia {
        bigint id PK
        bigint actividad FK
        bigint gestion FK
        varchar archivo
        varchar descripcion
        bigint autor FK
        datetime created_at
        varchar estado
        bigint revisado_por FK
        datetime revisado_en
        varchar motivo
    }
    User ||--o| Perfil : "user"
    Delegacion o|--o{ Perfil : "delegacion"
    Delegacion ||--o{ TipoAtencion : "delegacion"
    Delegacion ||--o{ SubAtencion : "delegacion"
    TipoAtencion ||--o{ SubAtencion : "tipo"
    Delegacion ||--o{ ItemMeta : "delegacion"
    Delegacion ||--o{ Atencion : "delegacion"
    TipoAtencion ||--o{ Atencion : "tipo"
    SubAtencion ||--o{ Atencion : "subatencion"
    User o|--o{ Atencion : "cliente"
    User ||--o{ Atencion : "responsable"
    Delegacion ||--o{ Organizacion : "delegacion"
    Delegacion ||--o{ GestionTubo : "delegacion"
    User o|--o{ GestionTubo : "solicitante_funcionario"
    User ||--o{ GestionTubo : "responsable"
    Atencion o|--o{ GestionTubo : "atencion"
    Organizacion o|--o{ GestionTubo : "organizacion"
    Delegacion ||--o{ CasoSocial : "delegacion"
    User ||--o{ CasoSocial : "responsable"
    TipoAtencion o|--o{ CasoSocial : "tipo"
    SubAtencion o|--o{ CasoSocial : "subatencion"
    GestionTubo o|--o{ CasoSocial : "gestion_tubo"
    Delegacion ||--o{ ActividadSGR : "delegacion"
    User ||--o{ ActividadSGR : "responsable"
    ItemMeta ||--o{ ActividadSGR : "item"
    User o|--o{ ActividadSGR : "informado_por"
    GestionTubo o|--o{ ActividadSGR : "gestion_tubo"
    CasoSocial o|--o{ ActividadSGR : "caso"
    User o|--o{ ActividadSGR : "verificado_por"
    Delegacion ||--o{ AusenciaSGR : "delegacion"
    User ||--o{ AusenciaSGR : "responsable"
    User ||--o{ AusenciaSGR : "registrado_por"
    Delegacion ||--o{ ReclamoSGR : "delegacion"
    User ||--o{ ReclamoSGR : "responsable"
    User ||--o{ ReclamoSGR : "registrado_por"
    ItemMeta ||--o{ MetaFuncionario : "item"
    User ||--o{ MetaFuncionario : "funcionario"
    User o|--o{ MetaFuncionario : "actualizado_por"
    Delegacion ||--o{ Carta : "delegacion"
    User ||--o{ Carta : "encargado"
    GestionTubo o|--o{ HistorialEstado : "gestion_tubo"
    Carta o|--o{ HistorialEstado : "carta"
    User ||--o{ HistorialEstado : "autor"
    ActividadSGR o|--o{ Evidencia : "actividad"
    GestionTubo o|--o{ Evidencia : "gestion"
    User ||--o{ Evidencia : "autor"
    User o|--o{ Evidencia : "revisado_por"
```

Evidencia tiene exactamente un destino: actividad o gestión del tubo. Cada envío conserva autor, fecha, archivo privado y decisión; una evidencia revisada no se sobrescribe. La restricción XOR y la integridad de la decisión se aplican también en MySQL.

Los diagramas anteriores de análisis se conservan como antecedentes. La documentación consolidada está en `docs/entrega-final/`.
