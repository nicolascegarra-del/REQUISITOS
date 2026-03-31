"use client";

import { useEffect, useState, useRef } from "react";
import { useParams } from "next/navigation";
import { apiClient } from "@/lib/api-client";
import { Plus, Trash2, Check, X, Pencil } from "lucide-react";

interface GlossaryTerm {
  id: string;
  term: string;
  definition: string;
  synonyms: string[];
  related_tables: string[];
  created_at: string;
}

interface EditState {
  id: string;
  term: string;
  definition: string;
  synonyms: string;
  related_tables: string;
}

const EMPTY_TERM: Omit<GlossaryTerm, "id" | "created_at"> = {
  term: "",
  definition: "",
  synonyms: [],
  related_tables: [],
};

function TagsInput({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  return (
    <input
      type="text"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      className="w-full rounded border border-gray-200 px-2 py-1 text-xs focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
    />
  );
}

function parseTags(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

function formatTags(tags: string[]): string {
  return tags.join(", ");
}

export default function GlossaryPage() {
  const { id: projectId } = useParams<{ id: string }>();
  const [terms, setTerms] = useState<GlossaryTerm[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editState, setEditState] = useState<EditState | null>(null);
  const [adding, setAdding] = useState(false);
  const [newTerm, setNewTerm] = useState({ term: "", definition: "", synonyms: "", related_tables: "" });
  const [saving, setSaving] = useState(false);
  const [search, setSearch] = useState("");
  const addRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetchTerms();
  }, [projectId]);

  useEffect(() => {
    if (adding) addRef.current?.focus();
  }, [adding]);

  const fetchTerms = async () => {
    try {
      const res = await apiClient.get<GlossaryTerm[]>(`/projects/${projectId}/glossary`);
      setTerms(res.data);
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      if (typeof detail === "object" && detail !== null && "code" in detail) return;
      setError("Error cargando el glosario");
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = async () => {
    if (!newTerm.term.trim() || !newTerm.definition.trim()) return;
    setSaving(true);
    try {
      const res = await apiClient.post<GlossaryTerm>(`/projects/${projectId}/glossary`, {
        term: newTerm.term.trim(),
        definition: newTerm.definition.trim(),
        synonyms: parseTags(newTerm.synonyms),
        related_tables: parseTags(newTerm.related_tables),
      });
      setTerms((prev) => [...prev, res.data].sort((a, b) => a.term.localeCompare(b.term)));
      setNewTerm({ term: "", definition: "", synonyms: "", related_tables: "" });
      setAdding(false);
    } catch {
      setError("Error al añadir el término");
    } finally {
      setSaving(false);
    }
  };

  const startEdit = (t: GlossaryTerm) => {
    setEditState({
      id: t.id,
      term: t.term,
      definition: t.definition,
      synonyms: formatTags(t.synonyms),
      related_tables: formatTags(t.related_tables),
    });
  };

  const cancelEdit = () => setEditState(null);

  const handleSaveEdit = async () => {
    if (!editState || !editState.term.trim() || !editState.definition.trim()) return;
    setSaving(true);
    try {
      const res = await apiClient.patch<GlossaryTerm>(`/projects/${projectId}/glossary/${editState.id}`, {
        term: editState.term.trim(),
        definition: editState.definition.trim(),
        synonyms: parseTags(editState.synonyms),
        related_tables: parseTags(editState.related_tables),
      });
      setTerms((prev) =>
        prev
          .map((t) => (t.id === editState.id ? res.data : t))
          .sort((a, b) => a.term.localeCompare(b.term))
      );
      setEditState(null);
    } catch {
      setError("Error al guardar el término");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("¿Eliminar este término del glosario?")) return;
    try {
      await apiClient.delete(`/projects/${projectId}/glossary/${id}`);
      setTerms((prev) => prev.filter((t) => t.id !== id));
    } catch {
      setError("Error al eliminar el término");
    }
  };

  const filtered = terms.filter(
    (t) =>
      t.term.toLowerCase().includes(search.toLowerCase()) ||
      t.definition.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <div className="text-sm text-klyp-gray">Cargando glosario...</div>;

  if (error && terms.length === 0) {
    return (
      <div className="rounded-md bg-amber-50 p-4 text-sm text-amber-800">
        {error === "Error cargando el glosario" ? (
          <>
            <p className="font-medium">Módulo no disponible</p>
            <p className="mt-1">El glosario requiere un plan Pro o superior.</p>
          </>
        ) : (
          error
        )}
      </div>
    );
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-klyp-navy font-display">Glosario</h1>
          <p className="mt-1 text-sm text-klyp-gray">
            Términos, definiciones y vocabulario del proyecto
          </p>
        </div>
        <button
          onClick={() => setAdding(true)}
          className="flex items-center gap-2 rounded-md bg-klyp-accent px-4 py-2 text-sm font-medium text-white hover:bg-klyp-navy-light"
        >
          <Plus size={16} />
          Añadir término
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Search */}
      {terms.length > 5 && (
        <div className="mb-4">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar término o definición..."
            className="w-full max-w-sm rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
          />
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-200 bg-klyp-pale">
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-klyp-navy w-1/5">
                Término
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-klyp-navy w-2/5">
                Definición
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-klyp-navy w-1/5">
                Sinónimos
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-klyp-navy w-1/5">
                Tablas relacionadas
              </th>
              <th className="w-20 px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {/* Add row */}
            {adding && (
              <tr className="bg-blue-50">
                <td className="px-4 py-3">
                  <input
                    ref={addRef}
                    type="text"
                    value={newTerm.term}
                    onChange={(e) => setNewTerm((p) => ({ ...p, term: e.target.value }))}
                    placeholder="Término *"
                    className="w-full rounded border border-gray-200 px-2 py-1 text-xs focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
                    onKeyDown={(e) => e.key === "Enter" && handleAdd()}
                  />
                </td>
                <td className="px-4 py-3">
                  <textarea
                    value={newTerm.definition}
                    onChange={(e) => setNewTerm((p) => ({ ...p, definition: e.target.value }))}
                    placeholder="Definición *"
                    rows={2}
                    className="w-full rounded border border-gray-200 px-2 py-1 text-xs focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent resize-none"
                  />
                </td>
                <td className="px-4 py-3">
                  <TagsInput
                    value={newTerm.synonyms}
                    onChange={(v) => setNewTerm((p) => ({ ...p, synonyms: v }))}
                    placeholder="sinónimo1, sinónimo2"
                  />
                </td>
                <td className="px-4 py-3">
                  <TagsInput
                    value={newTerm.related_tables}
                    onChange={(v) => setNewTerm((p) => ({ ...p, related_tables: v }))}
                    placeholder="tabla1, tabla2"
                  />
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-1">
                    <button
                      onClick={handleAdd}
                      disabled={saving || !newTerm.term.trim() || !newTerm.definition.trim()}
                      className="rounded p-1 text-green-600 hover:bg-green-50 disabled:opacity-40"
                      title="Guardar"
                    >
                      <Check size={16} />
                    </button>
                    <button
                      onClick={() => { setAdding(false); setNewTerm({ term: "", definition: "", synonyms: "", related_tables: "" }); }}
                      className="rounded p-1 text-gray-500 hover:bg-gray-100"
                      title="Cancelar"
                    >
                      <X size={16} />
                    </button>
                  </div>
                </td>
              </tr>
            )}

            {/* Existing rows */}
            {filtered.length === 0 && !adding ? (
              <tr>
                <td colSpan={5} className="px-4 py-12 text-center text-sm text-klyp-gray">
                  {search ? "No se encontraron términos" : "No hay términos aún. Añade el primero."}
                </td>
              </tr>
            ) : (
              filtered.map((t) =>
                editState?.id === t.id ? (
                  <tr key={t.id} className="bg-yellow-50">
                    <td className="px-4 py-3">
                      <input
                        type="text"
                        value={editState.term}
                        onChange={(e) => setEditState((p) => p && { ...p, term: e.target.value })}
                        className="w-full rounded border border-gray-200 px-2 py-1 text-xs focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <textarea
                        value={editState.definition}
                        onChange={(e) => setEditState((p) => p && { ...p, definition: e.target.value })}
                        rows={2}
                        className="w-full rounded border border-gray-200 px-2 py-1 text-xs focus:border-klyp-accent focus:outline-none focus:ring-1 focus:ring-klyp-accent resize-none"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <TagsInput
                        value={editState.synonyms}
                        onChange={(v) => setEditState((p) => p && { ...p, synonyms: v })}
                        placeholder="sinónimo1, sinónimo2"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <TagsInput
                        value={editState.related_tables}
                        onChange={(v) => setEditState((p) => p && { ...p, related_tables: v })}
                        placeholder="tabla1, tabla2"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1">
                        <button
                          onClick={handleSaveEdit}
                          disabled={saving}
                          className="rounded p-1 text-green-600 hover:bg-green-50 disabled:opacity-40"
                          title="Guardar"
                        >
                          <Check size={16} />
                        </button>
                        <button
                          onClick={cancelEdit}
                          className="rounded p-1 text-gray-500 hover:bg-gray-100"
                          title="Cancelar"
                        >
                          <X size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ) : (
                  <tr key={t.id} className="group hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3 font-medium text-klyp-navy">{t.term}</td>
                    <td className="px-4 py-3 text-klyp-text-dark">{t.definition}</td>
                    <td className="px-4 py-3">
                      {t.synonyms.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {t.synonyms.map((s) => (
                            <span
                              key={s}
                              className="rounded-full bg-klyp-pale px-2 py-0.5 text-xs text-klyp-navy"
                            >
                              {s}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-xs text-gray-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {t.related_tables.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {t.related_tables.map((rt) => (
                            <span
                              key={rt}
                              className="rounded-full bg-blue-50 px-2 py-0.5 text-xs text-blue-700"
                            >
                              {rt}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-xs text-gray-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                        <button
                          onClick={() => startEdit(t)}
                          className="rounded p-1 text-klyp-gray hover:text-klyp-accent hover:bg-blue-50"
                          title="Editar"
                        >
                          <Pencil size={14} />
                        </button>
                        <button
                          onClick={() => handleDelete(t.id)}
                          className="rounded p-1 text-klyp-gray hover:text-red-600 hover:bg-red-50"
                          title="Eliminar"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              )
            )}
          </tbody>
        </table>
      </div>

      {terms.length > 0 && (
        <p className="mt-3 text-xs text-klyp-gray">
          {terms.length} término{terms.length !== 1 ? "s" : ""} · Los sinónimos y tablas relacionadas se separan por comas
        </p>
      )}
    </div>
  );
}
