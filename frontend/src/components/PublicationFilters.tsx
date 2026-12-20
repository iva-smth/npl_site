// frontend/src/components/PublicationFilters.tsx
import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { directionsApi } from '../api/services/directions';
import { publicationsApi } from '../api/services/publications';
import { YearRangeSlider } from './YearRangeSlider';
import type { ResearchDirection } from '../types';

export type SearchArea = 'title' | 'abstract' | 'authors' | 'doi';

export const ALL_SEARCH_AREAS: SearchArea[] = [
  'title',
  'abstract',
  'authors',
  'doi',
];

const AREA_OPTIONS: Array<{ value: SearchArea; label: string }> = [
  { value: 'title', label: 'Название' },
  { value: 'abstract', label: 'Аннотация' },
  { value: 'authors', label: 'Авторы' },
  { value: 'doi', label: 'DOI' },
];

interface Props {
  selectedYearFrom: number | null;
  selectedYearTo: number | null;
  selectedDirId: number | null;
  ordering: string | null;
  selectedAreas: Set<SearchArea>;
  onYearFromChange: (y: number | null) => void;
  onYearToChange: (y: number | null) => void;
  onDirChange: (id: number | null) => void;
  onOrderingChange: (val: string | null) => void;
  onAreasChange: (areas: Set<SearchArea>) => void;
  /** Обе границы года одним атомарным обновлением URL */
  onYearRangeChange?: (from: number | null, to: number | null) => void;
}

/* ВАЖНО: компонент объявлен НА УРОВНЕ МОДУЛЯ.
   Раньше он создавался внутри PublicationFilters при каждом рендере,
   из-за чего React размонтировал и заново монтировал слайдер,
   обрывая перетаскивание после первого же шага. */
function FilterGroup({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mb-6">
      <h4 className="font-semibold text-gray-900 mb-3 text-sm uppercase tracking-wider">
        {title}
      </h4>
      {children}
    </div>
  );
}

export function PublicationFilters({
  selectedYearFrom,
  selectedYearTo,
  selectedDirId,
  ordering,
  selectedAreas,
  onYearFromChange,
  onYearToChange,
  onDirChange,
  onOrderingChange,
  onAreasChange,
  onYearRangeChange,
}: Props) {
  const [directions, setDirections] = useState<ResearchDirection[]>([]);
  const [availableYears, setAvailableYears] = useState<number[]>([]);

  useEffect(() => {
    let cancelled = false;

    directionsApi
      .getAll()
      .then((res) => {
        if (cancelled) return;
        if (res.data?.results) setDirections(res.data.results);
      })
      .catch((err) => console.error('Ошибка загрузки направлений:', err));

    publicationsApi
      .getYears()
      .then((res) => {
        if (cancelled) return;
        if (Array.isArray(res.data)) setAvailableYears(res.data);
      })
      .catch((err) => console.error('Ошибка загрузки годов:', err));

    return () => {
      cancelled = true;
    };
  }, []);

  const minYear = availableYears.length > 0 ? Math.min(...availableYears) : 2000;
  const maxYear = availableYears.length > 0 ? Math.max(...availableYears) : 2026;

  return (
    <aside className="w-full lg:w-1/4 shrink-0 space-y-6">
      <div className="bg-white p-5 rounded-xl shadow-sm border border-gray-100 sticky top-24">
        <FilterGroup title="Где искать">
          <div className="space-y-1">
            {AREA_OPTIONS.map(({ value, label }) => {
              const isChecked = selectedAreas.has(value);
              // Последнюю активную галочку снять нельзя — минимум одна
              // область всегда должна быть выбрана.
              const isLastChecked = isChecked && selectedAreas.size === 1;
              return (
                <label
                  key={value}
                  className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
                    isLastChecked
                      ? 'cursor-not-allowed'
                      : 'cursor-pointer hover:bg-gray-50'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={isChecked}
                    disabled={isLastChecked}
                    onChange={(e) => {
                      const next = new Set(selectedAreas);
                      if (e.target.checked) next.add(value);
                      else next.delete(value);
                      onAreasChange(next);
                    }}
                    className="w-4 h-4 rounded border-gray-300 text-primary focus:ring-2 focus:ring-primary cursor-pointer disabled:cursor-not-allowed"
                  />
                  <span className="text-gray-700">{label}</span>
                </label>
              );
            })}
          </div>
        </FilterGroup>

        <FilterGroup title="Период публикации">
          <YearRangeSlider
            minYear={minYear}
            maxYear={maxYear}
            yearFrom={selectedYearFrom}
            yearTo={selectedYearTo}
            onYearFromChange={onYearFromChange}
            onYearToChange={onYearToChange}
            onRangeChange={onYearRangeChange}
          />
        </FilterGroup>

        <FilterGroup title="Сортировка">
          <select
            value={ordering || 'default'}
            onChange={(e) =>
              onOrderingChange(e.target.value === 'default' ? null : e.target.value)
            }
            className="w-full p-2 border rounded-lg bg-gray-50 focus:ring-2 focus:ring-primary outline-none text-sm"
          >
            <option value="default">По умолчанию (новые)</option>
            <option value="title">По названию (А-Я)</option>
            <option value="-title">По названию (Я-А)</option>
            <option value="year">По году (старые сначала)</option>
            <option value="-year">По году (новые сначала)</option>
          </select>
        </FilterGroup>

        <FilterGroup title="Направление">
          <div className="space-y-2">
            <button
              onClick={() => onDirChange(null)}
              className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
                !selectedDirId
                  ? 'bg-primary text-white font-medium'
                  : 'hover:bg-gray-50 text-gray-700'
              }`}
            >
              Все направления
            </button>
            {directions.map((d) => (
              <button
                key={d.id}
                onClick={() => onDirChange(d.id)}
                className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
                  selectedDirId === d.id
                    ? 'bg-primary text-white font-medium'
                    : 'hover:bg-gray-50 text-gray-700'
                }`}
              >
                {d.title}
              </button>
            ))}
          </div>
        </FilterGroup>
      </div>
    </aside>
  );
}