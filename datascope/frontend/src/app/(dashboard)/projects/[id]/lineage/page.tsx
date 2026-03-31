"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Database,
  GitBranch,
  Plus,
  Trash2,
  TrendingUp,
  X,
} from "lucide-react";
import { apiClient } from "@/lib/api-client";

// ── Types ────────────────────────────────────────────────────────────────────

interface Column {
  name: string;
  type: string;
  description: string;
}

interface DataTable {
  id: string;
  name: string;
  source_system: string | null;
  owner: string | null;
  update_frequency: string | null;
  description: string | null;
  columns_json: Column[];
  created_at: string;
}

interface Kpi {
  id: string;
  name: string;
  category: string | null;
  formula: string | null;
  sql: string | null;
  unit: string | null;
  description: string | null;
  source_table_ids: string[];
  created_at: string;
}

interface Dependency {
  id: string;
  source_table_id: string;
  source_table_name: string | null;
  target_table_id: string;
  target_table_name: string | null;
  join_type: string;
  join_condition: string | null;
}

type Tab = "tables" | "kpis" | "dependencies";

// ── Table Modal ───────────────────────────────────────────────────────────────

function TableModal({
  initial,
  onSave,
  onClose,
}: {
  initial?: Partial<DataTable>;
  onSave: (data: Omit<DataTable, "id" | "created_at">) => Promise<void>;
  onClose: () => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [sourceSystem, setSourceSystem] = useState(initial?.source_system ?? "");
  const [owner, setOwner] = useState(initial?.owner ?? "");
  const [frequency, setFrequency] = useState(initial?.update_frequency ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [columns, setColumns] = useState<Column[]>(initial?.columns_json ?? []);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function addColumn() {
    setColumns([...columns, { name: "", type: "VARCHAR", description: "" }]);
  }

  function removeColumn(i: number) {
    setColumns(columns.filter((_, idx) => idx !== i));
  }

  function updateColumn(i: number, field: keyof Column, value: string) {
    setColumns(columns.map((c, idx) => (idx === i ? { ...c, [field]: value } : c)));
  }

  async function handleSave() {
    if (!name.trim()) {
      setError("El nombre es obligatorio");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({
        project_id: "",
        name: name.trim(),
        source_system: sourceSystem || null,
        owner: owner || null,
        update_frequency: frequency || null,
        description: description || null,
        columns_json: columns,
      } as any);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg ?? "Error al guardar");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-lg rounded-lg bg-white shadow-xl flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between border-b px-5 py-3">
          <h2 className="font-bold text-klyp-navy font-display">
            {initial?.id ? "Editar tabla" : "Nueva tabla"}
          </h2>
          <button onClick={onClose} className="text-klyp-gray hover:text-klyp-navy">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="overflow-y-auto flex-1 p-5 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Nombre *</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Sistema fuente</label>
              <input
                value={sourceSystem}
                onChange={(e) => setSourceSystem(e.target.value)}
                placeholder="Ej: SAP, Salesforce"
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Propietario</label>
              <input
                value={owner}
                onChange={(e) => setOwner(e.target.value)}
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Frecuencia</label>
              <input
                value={frequency}
                onChange={(e) => setFrequency(e.target.value)}
                placeholder="Ej: Diaria, Semanal"
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Descripción</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={2}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent resize-none"
            />
          </div>

          {/* Columnas */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-xs font-medium text-klyp-text-dark">Columnas ({columns.length})</label>
              <button
                onClick={addColumn}
                className="flex items-center gap-1 text-xs text-klyp-accent hover:underline"
              >
                <Plus className="h-3 w-3" /> Añadir columna
              </button>
            </div>
            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              {columns.map((col, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input
                    value={col.name}
                    onChange={(e) => updateColumn(i, "name", e.target.value)}
                    placeholder="nombre"
                    className="flex-1 rounded border border-gray-200 px-2 py-1 text-xs outline-none focus:border-klyp-accent"
                  />
                  <select
                    value={col.type}
                    onChange={(e) => updateColumn(i, "type", e.target.value)}
                    className="rounded border border-gray-200 px-2 py-1 text-xs outline-none focus:border-klyp-accent"
                  >
                    {["VARCHAR", "INT", "BIGINT", "FLOAT", "DECIMAL", "BOOLEAN", "DATE", "TIMESTAMP", "TEXT", "JSON", "UUID"].map(
                      (t) => <option key={t}>{t}</option>
                    )}
                  </select>
                  <input
                    value={col.description}
                    onChange={(e) => updateColumn(i, "description", e.target.value)}
                    placeholder="descripción"
                    className="flex-1 rounded border border-gray-200 px-2 py-1 text-xs outline-none focus:border-klyp-accent"
                  />
                  <button onClick={() => removeColumn(i)} className="text-red-400 hover:text-red-600">
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>

        <div className="flex justify-end gap-3 border-t px-5 py-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50"
          >
            {saving ? "Guardando..." : "Guardar"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── KPI Modal ─────────────────────────────────────────────────────────────────

function KpiModal({
  initial,
  tables,
  onSave,
  onClose,
}: {
  initial?: Partial<Kpi>;
  tables: DataTable[];
  onSave: (data: any) => Promise<void>;
  onClose: () => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [category, setCategory] = useState(initial?.category ?? "");
  const [formula, setFormula] = useState(initial?.formula ?? "");
  const [sql, setSql] = useState(initial?.sql ?? "");
  const [unit, setUnit] = useState(initial?.unit ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [selectedTables, setSelectedTables] = useState<string[]>(initial?.source_table_ids ?? []);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggleTable(id: string) {
    setSelectedTables((prev) =>
      prev.includes(id) ? prev.filter((t) => t !== id) : [...prev, id]
    );
  }

  async function handleSave() {
    if (!name.trim()) {
      setError("El nombre es obligatorio");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({
        name: name.trim(),
        category: category || null,
        formula: formula || null,
        sql: sql || null,
        unit: unit || null,
        description: description || null,
        source_table_ids: selectedTables,
      });
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg ?? "Error al guardar");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-lg rounded-lg bg-white shadow-xl flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between border-b px-5 py-3">
          <h2 className="font-bold text-klyp-navy font-display">
            {initial?.id ? "Editar KPI" : "Nuevo KPI"}
          </h2>
          <button onClick={onClose} className="text-klyp-gray hover:text-klyp-navy">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="overflow-y-auto flex-1 p-5 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Nombre *</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Categoría</label>
              <input
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                placeholder="Ej: Ventas, Marketing"
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Unidad</label>
              <input
                value={unit}
                onChange={(e) => setUnit(e.target.value)}
                placeholder="Ej: €, %, unidades"
                className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-klyp-text-dark">Fórmula (negocio)</label>
            <input
              value={formula}
              onChange={(e) => setFormula(e.target.value)}
              placeholder="Ej: Ventas / Clientes activos"
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm font-mono outline-none focus:border-klyp-accent"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-klyp-text-dark">SQL</label>
            <textarea
              value={sql}
              onChange={(e) => setSql(e.target.value)}
              placeholder="SELECT SUM(amount) / COUNT(DISTINCT customer_id) FROM orders"
              rows={4}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs font-mono outline-none focus:border-klyp-accent resize-none"
            />
          </div>

          {tables.length > 0 && (
            <div>
              <label className="mb-2 block text-xs font-medium text-klyp-text-dark">
                Tablas fuente
              </label>
              <div className="flex flex-wrap gap-2">
                {tables.map((t) => (
                  <button
                    key={t.id}
                    onClick={() => toggleTable(t.id)}
                    className={`rounded-md px-2 py-1 text-xs transition-colors ${
                      selectedTables.includes(t.id)
                        ? "bg-klyp-accent text-white"
                        : "border border-gray-200 text-klyp-gray hover:bg-klyp-pale"
                    }`}
                  >
                    {t.name}
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>

        <div className="flex justify-end gap-3 border-t px-5 py-3">
          <button
            onClick={onClose}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-klyp-gray hover:bg-gray-50"
          >
            Cancelar
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50"
          >
            {saving ? "Guardando..." : "Guardar"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function LineagePage() {
  const { id: projectId } = useParams<{ id: string }>();
  const [tab, setTab] = useState<Tab>("tables");

  const [tables, setTables] = useState<DataTable[]>([]);
  const [kpis, setKpis] = useState<Kpi[]>([]);
  const [deps, setDeps] = useState<Dependency[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showTableModal, setShowTableModal] = useState(false);
  const [editingTable, setEditingTable] = useState<DataTable | null>(null);
  const [showKpiModal, setShowKpiModal] = useState(false);
  const [editingKpi, setEditingKpi] = useState<Kpi | null>(null);

  // Dependency form
  const [depSource, setDepSource] = useState("");
  const [depTarget, setDepTarget] = useState("");
  const [depJoinType, setDepJoinType] = useState("INNER JOIN");
  const [depCondition, setDepCondition] = useState("");

  async function fetchAll() {
    setLoading(true);
    try {
      const [tablesRes, kpisRes, depsRes] = await Promise.all([
        apiClient.get<DataTable[]>(`/projects/${projectId}/lineage/tables`),
        apiClient.get<Kpi[]>(`/projects/${projectId}/lineage/kpis`),
        apiClient.get<Dependency[]>(`/projects/${projectId}/lineage/dependencies`),
      ]);
      setTables(tablesRes.data);
      setKpis(kpisRes.data);
      setDeps(depsRes.data);
    } catch (err: unknown) {
      const status = (err as any)?.response?.status;
      if (status === 403) setError("Tu plan no incluye el módulo de linaje. Actualiza a Pro.");
      else setError("Error cargando datos de linaje");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchAll(); }, [projectId]);

  async function saveTable(data: any) {
    if (editingTable) {
      await apiClient.patch(`/projects/${projectId}/lineage/tables/${editingTable.id}`, data);
    } else {
      await apiClient.post(`/projects/${projectId}/lineage/tables`, data);
    }
    setShowTableModal(false);
    setEditingTable(null);
    fetchAll();
  }

  async function deleteTable(id: string) {
    if (!confirm("¿Eliminar esta tabla?")) return;
    await apiClient.delete(`/projects/${projectId}/lineage/tables/${id}`);
    fetchAll();
  }

  async function saveKpi(data: any) {
    if (editingKpi) {
      await apiClient.patch(`/projects/${projectId}/lineage/kpis/${editingKpi.id}`, data);
    } else {
      await apiClient.post(`/projects/${projectId}/lineage/kpis`, data);
    }
    setShowKpiModal(false);
    setEditingKpi(null);
    fetchAll();
  }

  async function deleteKpi(id: string) {
    if (!confirm("¿Eliminar este KPI?")) return;
    await apiClient.delete(`/projects/${projectId}/lineage/kpis/${id}`);
    fetchAll();
  }

  async function createDependency() {
    if (!depSource || !depTarget) return;
    await apiClient.post(`/projects/${projectId}/lineage/dependencies`, {
      source_table_id: depSource,
      target_table_id: depTarget,
      join_type: depJoinType,
      join_condition: depCondition || null,
    });
    setDepSource(""); setDepTarget(""); setDepCondition("");
    fetchAll();
  }

  async function deleteDep(id: string) {
    await apiClient.delete(`/projects/${projectId}/lineage/dependencies/${id}`);
    fetchAll();
  }

  if (loading) return <div className="text-sm text-klyp-gray">Cargando linaje...</div>;

  if (error) {
    return (
      <div className="rounded-md bg-orange-50 p-4 text-sm text-orange-800">
        {error}
      </div>
    );
  }

  return (
    <>
      {(showTableModal || editingTable) && (
        <TableModal
          initial={editingTable ?? undefined}
          onSave={saveTable}
          onClose={() => { setShowTableModal(false); setEditingTable(null); }}
        />
      )}
      {(showKpiModal || editingKpi) && (
        <KpiModal
          initial={editingKpi ?? undefined}
          tables={tables}
          onSave={saveKpi}
          onClose={() => { setShowKpiModal(false); setEditingKpi(null); }}
        />
      )}

      <div className="mb-4">
        <Link
          href={`/dashboard/projects/${projectId}`}
          className="inline-flex items-center gap-1 text-sm text-klyp-gray hover:text-klyp-accent"
        >
          <ArrowLeft className="h-3 w-3" /> Proyecto
        </Link>
        <h1 className="mt-2 text-xl font-bold text-klyp-navy font-display">Linaje de Datos</h1>
      </div>

      {/* Tabs */}
      <div className="mb-4 flex gap-1 border-b border-gray-200">
        {([
          { key: "tables", label: "Tablas", icon: Database },
          { key: "kpis", label: "KPIs", icon: TrendingUp },
          { key: "dependencies", label: "Dependencias", icon: GitBranch },
        ] as const).map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`flex items-center gap-2 px-4 py-2 text-sm border-b-2 transition-colors ${
              tab === key
                ? "border-klyp-accent text-klyp-accent font-medium"
                : "border-transparent text-klyp-gray hover:text-klyp-text-dark"
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
            <span className="rounded-full bg-klyp-pale px-1.5 text-xs text-klyp-gray">
              {key === "tables" ? tables.length : key === "kpis" ? kpis.length : deps.length}
            </span>
          </button>
        ))}
      </div>

      {/* Tab: Tablas */}
      {tab === "tables" && (
        <div>
          <div className="mb-3 flex justify-end">
            <button
              onClick={() => setShowTableModal(true)}
              className="flex items-center gap-2 rounded-md bg-klyp-accent px-3 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
            >
              <Plus className="h-4 w-4" /> Nueva tabla
            </button>
          </div>
          {tables.length === 0 ? (
            <p className="text-center text-sm text-klyp-gray py-8">Sin tablas documentadas.</p>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {tables.map((t) => (
                <div key={t.id} className="rounded-lg bg-white p-4 shadow-sm">
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div>
                      <p className="font-medium text-klyp-text-dark">{t.name}</p>
                      {t.source_system && (
                        <p className="text-xs text-klyp-gray">{t.source_system}</p>
                      )}
                    </div>
                    <div className="flex gap-1">
                      <button
                        onClick={() => setEditingTable(t)}
                        className="text-xs text-klyp-accent hover:underline"
                      >
                        Editar
                      </button>
                      <button
                        onClick={() => deleteTable(t.id)}
                        className="text-xs text-red-400 hover:text-red-600 ml-2"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                  {t.columns_json.length > 0 && (
                    <div className="mt-2 space-y-0.5">
                      {t.columns_json.slice(0, 5).map((col, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs text-klyp-gray">
                          <span className="font-mono text-klyp-text-dark">{col.name}</span>
                          <span className="rounded bg-klyp-pale px-1 text-[10px]">{col.type}</span>
                          {col.description && <span className="truncate">{col.description}</span>}
                        </div>
                      ))}
                      {t.columns_json.length > 5 && (
                        <p className="text-xs text-klyp-gray">+{t.columns_json.length - 5} más</p>
                      )}
                    </div>
                  )}
                  {t.owner && <p className="mt-2 text-xs text-klyp-gray">Propietario: {t.owner}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab: KPIs */}
      {tab === "kpis" && (
        <div>
          <div className="mb-3 flex justify-end">
            <button
              onClick={() => setShowKpiModal(true)}
              className="flex items-center gap-2 rounded-md bg-klyp-accent px-3 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
            >
              <Plus className="h-4 w-4" /> Nuevo KPI
            </button>
          </div>
          {kpis.length === 0 ? (
            <p className="text-center text-sm text-klyp-gray py-8">Sin KPIs documentados.</p>
          ) : (
            <div className="space-y-3">
              {kpis.map((k) => (
                <div key={k.id} className="rounded-lg bg-white p-4 shadow-sm">
                  <div className="flex items-start justify-between">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-klyp-text-dark">{k.name}</p>
                        {k.category && (
                          <span className="rounded-full bg-klyp-pale px-2 py-0.5 text-xs text-klyp-gray">
                            {k.category}
                          </span>
                        )}
                        {k.unit && <span className="text-xs text-klyp-gray">[{k.unit}]</span>}
                      </div>
                      {k.formula && (
                        <p className="mt-1 text-xs font-mono text-klyp-accent">{k.formula}</p>
                      )}
                      {k.sql && (
                        <pre className="mt-2 overflow-x-auto rounded bg-gray-50 p-2 text-xs font-mono text-klyp-text-dark whitespace-pre-wrap">
                          {k.sql}
                        </pre>
                      )}
                      {k.source_table_ids.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1">
                          {k.source_table_ids.map((tid) => {
                            const tbl = tables.find((t) => t.id === tid);
                            return (
                              <span key={tid} className="rounded bg-klyp-pale px-1.5 py-0.5 text-[10px] text-klyp-gray">
                                {tbl?.name ?? tid}
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                    <div className="flex gap-1 ml-3">
                      <button onClick={() => setEditingKpi(k)} className="text-xs text-klyp-accent hover:underline">
                        Editar
                      </button>
                      <button onClick={() => deleteKpi(k.id)} className="text-xs text-red-400 hover:text-red-600 ml-2">
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab: Dependencias */}
      {tab === "dependencies" && (
        <div>
          {/* Formulario añadir dependencia */}
          <div className="mb-4 rounded-lg bg-white p-4 shadow-sm">
            <p className="mb-3 text-sm font-medium text-klyp-text-dark">Nueva dependencia</p>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={depSource}
                onChange={(e) => setDepSource(e.target.value)}
                className="rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              >
                <option value="">Tabla origen</option>
                {tables.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
              <select
                value={depJoinType}
                onChange={(e) => setDepJoinType(e.target.value)}
                className="rounded-md border border-gray-200 px-2 py-2 text-sm outline-none focus:border-klyp-accent"
              >
                {["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "FULL JOIN", "CROSS JOIN"].map(
                  (jt) => <option key={jt}>{jt}</option>
                )}
              </select>
              <select
                value={depTarget}
                onChange={(e) => setDepTarget(e.target.value)}
                className="rounded-md border border-gray-200 px-3 py-2 text-sm outline-none focus:border-klyp-accent"
              >
                <option value="">Tabla destino</option>
                {tables.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
              <input
                value={depCondition}
                onChange={(e) => setDepCondition(e.target.value)}
                placeholder="ON: t1.id = t2.fk"
                className="flex-1 rounded-md border border-gray-200 px-3 py-2 text-sm font-mono outline-none focus:border-klyp-accent"
              />
              <button
                onClick={createDependency}
                disabled={!depSource || !depTarget}
                className="rounded-md bg-klyp-accent px-3 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </div>

          {deps.length === 0 ? (
            <p className="text-center text-sm text-klyp-gray py-8">Sin dependencias documentadas.</p>
          ) : (
            <div className="space-y-2">
              {deps.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg bg-white px-4 py-3 shadow-sm">
                  <div className="flex items-center gap-2 text-sm">
                    <span className="font-mono font-medium text-klyp-text-dark">
                      {d.source_table_name ?? d.source_table_id}
                    </span>
                    <span className="rounded bg-klyp-pale px-2 py-0.5 text-xs text-klyp-gray">
                      {d.join_type}
                    </span>
                    <span className="font-mono font-medium text-klyp-text-dark">
                      {d.target_table_name ?? d.target_table_id}
                    </span>
                    {d.join_condition && (
                      <span className="text-xs text-klyp-gray font-mono">
                        ON: {d.join_condition}
                      </span>
                    )}
                  </div>
                  <button onClick={() => deleteDep(d.id)} className="text-red-400 hover:text-red-600">
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </>
  );
}
