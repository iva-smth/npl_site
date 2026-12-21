// frontend/src/pages/public/EquipmentPage.tsx
import { useCallback, useEffect, useState, useMemo } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { equipmentApi } from '../../api/services/equipment';
import { useSmartSearch } from '../../hooks/useSmartSearch';
import { SearchHint } from '../../components/SearchHint';
import type {
  Equipment,
  EquipmentCategory,
  EquipmentDirectionWithGroups,
} from '../../types';

// ============================================================
// Дерево категорий (локальный компонент)
// ============================================================
interface CategoryTreeProps {
  categories: EquipmentCategory[];
  onSelect: (id: number | null) => void;
  selectedId: number | null;
}

function CategoryTree({ categories, onSelect, selectedId }: CategoryTreeProps) {
  if (!Array.isArray(categories)) return null;
  return (
    <ul className="space-y-1 pl-3 border-l border-gray-200 ml-1">
      {categories.map((cat) => (
        <li key={cat.id}>
          <button
            onClick={() => onSelect(cat.id)}
            className={`text-left w-full py-1.5 px-2 rounded text-sm transition-colors ${
              selectedId === cat.id
                ? 'bg-primary text-white font-bold'
                : 'hover:bg-gray-100 text-gray-700'
            }`}
          >
            {cat.title}
          </button>
          {cat.children && cat.children.length > 0 && (
            <CategoryTree
              categories={cat.children}
              onSelect={onSelect}
              selectedId={selectedId}
            />
          )}
        </li>
      ))}
    </ul>
  );
}

// ============================================================
// Дерево направлений с группами
// ============================================================
interface DirectionTreeProps {
  directions: EquipmentDirectionWithGroups[];
  selectedDirId: number | null;
  selectedGroupId: number | null;
  onDirChange: (id: number | null) => void;
  onGroupChange: (dirId: number, groupId: number) => void;
}

function DirectionTree({
  directions,
  selectedDirId,
  selectedGroupId,
  onDirChange,
  onGroupChange,
}: DirectionTreeProps) {
  return (
    <div className="space-y-1">
      <button
        onClick={() => onDirChange(null)}
        className={`w-full text-left py-2 px-3 rounded-lg mb-2 transition-colors text-sm font-medium ${
          !selectedDirId && !selectedGroupId
            ? 'bg-primary text-white'
            : 'hover:bg-gray-50 text-gray-700'
        }`}
      >
        Все направления
      </button>
      {directions.map((dir) => {
        const isDirSelected = selectedDirId === dir.id && !selectedGroupId;
        const hasGroups = dir.groups && dir.groups.length > 0;
        return (
          <div key={dir.id} className="mb-1">
            <button
              onClick={() => onDirChange(dir.id)}
              className={`w-full flex items-center justify-between py-2 px-3 rounded-lg transition-colors text-sm ${
                isDirSelected
                  ? 'bg-primary text-white font-bold'
                  : 'hover:bg-gray-50 text-gray-700'
              }`}
            >
              <span className="truncate">{dir.title}</span>
              {hasGroups && <span className="w-4" />}
            </button>
            {hasGroups && (
              <div className="ml-4 mt-1 space-y-1 border-l-2 border-gray-100 pl-3">
                {dir.groups.map((group) => (
                  <button
                    key={group.id}
                    onClick={() => onGroupChange(dir.id, group.id)}
                    className={`w-full text-left py-1.5 px-3 rounded-md transition-colors text-sm ${
                      selectedGroupId === group.id
                        ? 'bg-blue-100 text-blue-800 font-bold'
                        : 'hover:bg-gray-50 text-gray-600'
                    }`}
                  >
                    {group.title}
                  </button>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ============================================================
// Основная страница
// ============================================================
export function EquipmentPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  // Читаем параметры из URL
  const searchParam = searchParams.get('search') || '';
  const categoryParam = searchParams.get('category');
  const directionParam = searchParams.get('direction');
  const groupParam = searchParams.get('group');

  const selectedCategoryId = categoryParam ? Number(categoryParam) : null;
  const selectedDirId = directionParam ? Number(directionParam) : null;
  const selectedGroupId = groupParam ? Number(groupParam) : null;

  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [directions, setDirections] = useState<EquipmentDirectionWithGroups[]>([]);
  const [loadingFilters, setLoadingFilters] = useState(true);

  // Формируем extraParams из фильтров
  const extraParams = useMemo(() => {
    const params: Record<string, string | number | null | undefined> = {};
    if (selectedCategoryId !== null) params.category = selectedCategoryId;
    if (selectedDirId !== null) params.direction = selectedDirId;
    if (selectedGroupId !== null) params.group = selectedGroupId;
    return params;
  }, [selectedCategoryId, selectedDirId, selectedGroupId]);

  // Умный поиск через сервер
  const {
    data: searchData,
    loading: searchLoading,
    query: searchQuery,
    setQuery: setSearchQuery,
  } = useSmartSearch<Equipment>({
    endpoint: '/equipment/search/',
    initialQuery: searchParam,
    extraParams,
  });

  // Загрузка фильтров
  useEffect(() => {
    Promise.allSettled([
      equipmentApi.getCategories(),
      equipmentApi.getFilterOptions(),
    ])
      .then(([catResult, dirResult]) => {
        if (catResult.status === 'fulfilled') {
          const catData = catResult.value.data;
          if (Array.isArray(catData)) setCategories(catData);
          else if (catData && typeof catData === 'object' && 'results' in catData) {
            setCategories((catData as any).results);
          }
        } else {
          console.error('Ошибка загрузки категорий:', catResult.reason);
        }
        if (dirResult.status === 'fulfilled') {
          if (Array.isArray(dirResult.value.data)) setDirections(dirResult.value.data);
        } else {
          console.error('Ошибка загрузки направлений:', dirResult.reason);
        }
      })
      .finally(() => setLoadingFilters(false));
  }, []);

  const handleSearchChange = useCallback(
    (value: string) => {
      setSearchQuery(value);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value) next.set('search', value);
          else next.delete('search');
          return next;
        },
        { replace: true },
      );
    },
    [setSearchQuery, setSearchParams],
  );

  const filteredResults = searchData?.results || [];

  const handleCategorySelect = (id: number | null) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (id !== null) next.set('category', String(id));
        else next.delete('category');
        return next;
      },
      { replace: true },
    );
  };

  const handleDirSelect = (id: number | null) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (id !== null) next.set('direction', String(id));
        else next.delete('direction');
        next.delete('group');
        return next;
      },
      { replace: true },
    );
  };

  const handleGroupSelect = (dirId: number, groupId: number) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('direction', String(dirId));
        next.set('group', String(groupId));
        return next;
      },
      { replace: true },
    );
  };

  /** Сброс ВСЕХ фильтров одним действием. */
  const handleResetAll = () => {
    setSearchQuery('');
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.delete('search');
        next.delete('category');
        next.delete('direction');
        next.delete('group');
        return next;
      },
      { replace: true },
    );
  };

  // Активные фильтры
  const activeFilters = useMemo(() => {
    const filters: Array<{ key: string; label: string; onClear: () => void }> = [];

    if (selectedCategoryId !== null) {
      const findCategoryById = (cats: EquipmentCategory[], id: number): EquipmentCategory | null => {
        for (const c of cats) {
          if (c.id === id) return c;
          if (c.children) {
            const found = findCategoryById(c.children, id);
            if (found) return found;
          }
        }
        return null;
      };
      const cat = findCategoryById(categories, selectedCategoryId);
      if (cat) {
        filters.push({
          key: 'cat',
          label: `Категория: ${cat.title}`,
          onClear: () => handleCategorySelect(null),
        });
      }
    }

    if (selectedGroupId !== null) {
      const dir = directions.find((d) => d.id === selectedDirId);
      const group = dir?.groups.find((g) => g.id === selectedGroupId);
      if (group) {
        filters.push({
          key: 'group',
          label: `Группа: ${group.title}`,
          onClear: () => handleDirSelect(null),
        });
      }
    } else if (selectedDirId !== null) {
      const dir = directions.find((d) => d.id === selectedDirId);
      if (dir) {
        filters.push({
          key: 'dir',
          label: `Направление: ${dir.title}`,
          onClear: () => handleDirSelect(null),
        });
      }
    }

    if (searchQuery) {
      filters.push({
        key: 'search',
        label: `Поиск: «${searchQuery}»`,
        onClear: () => handleSearchChange(''),
      });
    }

    return filters;
  }, [
    selectedCategoryId,
    selectedDirId,
    selectedGroupId,
    searchQuery,
    categories,
    directions,
    handleSearchChange,
  ]);

  const hasActiveFilters = activeFilters.length > 0;

  return (
    <div className="container mx-auto px-4 py-8">
      <h1 className="text-3xl font-bold mb-6">Каталог оборудования</h1>
      <div className="flex flex-col lg:flex-row gap-8">
        {/* ============ ЛЕВАЯ КОЛОНКА: ФИЛЬТРЫ ============ */}
        <aside className="w-full lg:w-1/4 shrink-0 space-y-6">
          <div className="bg-white p-5 rounded-xl shadow-sm border border-gray-100 sticky top-24">
            {/* Поиск */}
            <div className="mb-6">
              <h4 className="font-semibold text-gray-900 mb-3 text-sm uppercase tracking-wider">Поиск</h4>
              <input
                type="text"
                placeholder="Название оборудования..."
                value={searchQuery}
                onChange={(e) => handleSearchChange(e.target.value)}
                className="w-full px-3 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary text-sm"
              />
            </div>

            {/* Направления и группы */}
            <div className="mb-6">
              <h4 className="font-semibold text-gray-900 mb-3 text-sm uppercase tracking-wider">Направления и группы</h4>
              <DirectionTree
                directions={directions}
                selectedDirId={selectedDirId}
                selectedGroupId={selectedGroupId}
                onDirChange={handleDirSelect}
                onGroupChange={handleGroupSelect}
              />
            </div>

            {/* Категории */}
            <div className="mb-4">
              <h4 className="font-semibold text-gray-900 mb-3 text-sm uppercase tracking-wider">Категории</h4>
              <button
                onClick={() => handleCategorySelect(null)}
                className={`w-full text-left py-2 px-3 rounded-lg mb-2 transition-colors text-sm font-medium ${
                  selectedCategoryId === null
                    ? 'bg-primary text-white'
                    : 'hover:bg-gray-50 text-gray-700'
                }`}
              >
                Все категории
              </button>
              {loadingFilters ? (
                <p className="text-gray-500 text-sm">Загрузка...</p>
              ) : (
                <CategoryTree
                  categories={categories}
                  onSelect={handleCategorySelect}
                  selectedId={selectedCategoryId}
                />
              )}
            </div>
          </div>
        </aside>

        {/* ============ ПРАВАЯ КОЛОНКА: СПИСОК ============ */}
        <main className="w-full lg:w-3/4">
          {/* Область активных фильтров */}
          {hasActiveFilters && (
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <span className="text-gray-500 text-sm">Активные:</span>
              {activeFilters.map((f) => (
                <span
                  key={f.key}
                  className="inline-flex items-center gap-1.5 px-3 py-1 bg-blue-50 text-blue-700 rounded-full font-medium text-sm border border-blue-100"
                >
                  {f.label}
                  <button
                    onClick={f.onClear}
                    className="ml-0.5 hover:bg-blue-200 rounded-full p-0.5 transition-colors focus:outline-none"
                    title="Убрать фильтр"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
                      <line x1="18" y1="6" x2="6" y2="18"></line>
                      <line x1="6" y1="6" x2="18" y2="18"></line>
                    </svg>
                  </button>
                </span>
              ))}
              <button
                type="button"
                onClick={handleResetAll}
                className="ml-1 px-3 py-1 text-xs font-medium text-gray-600 hover:text-red-600 hover:bg-gray-100 rounded-full transition-colors"
              >
                Сбросить всё
              </button>
            </div>
          )}

          {/* Подсказка о раскладке / нечётком поиске */}
          <SearchHint
            query={searchQuery}
            usedQuery={searchData?.used_query || null}
            isApproximate={searchData?.is_approximate || false}
            onReset={() => handleSearchChange('')}
          />

          {searchLoading ? (
            <div className="text-center py-10 text-gray-500">Поиск...</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {filteredResults.length > 0 ? (
                filteredResults.map((item) => (
                  <Link
                    key={item.id}
                    to={`/equipment/${item.slug}`}
                    className="border rounded-lg overflow-hidden hover:shadow-lg transition bg-white flex flex-col h-full"
                  >
                    {item.image_url ? (
                      <img src={item.image_url} alt={item.title} className="w-full h-48 object-cover" />
                    ) : (
                      <div className="w-full h-48 bg-gray-200 flex items-center justify-center text-gray-500">Нет фото</div>
                    )}
                    <div className="p-4 flex-grow">
                      <h2 className="text-xl font-bold mb-2">{item.title}</h2>
                      <div className="p-4 flex-grow">
                        <h2 className="text-xl font-bold mb-2">{item.title}</h2>
                        <div className="flex flex-wrap gap-1 mb-2">
                          {item.category && (
                            <Link
                              to={`/equipment?category=${item.category.id}`}
                              className="inline-block bg-blue-100 text-blue-800 text-xs px-2 py-1 rounded hover:bg-blue-200 transition-colors"
                            >
                              {item.category.title}
                            </Link>
                          )}
                          {item.group_title && item.direction && item.group && (
                            <Link
                              to={`/equipment?direction=${item.direction}&group=${item.group}`}
                              className="inline-block bg-amber-100 text-amber-800 text-xs px-2 py-1 rounded hover:bg-amber-200 transition-colors"
                            >
                              {item.group_title}
                            </Link>
                          )}
                        </div>
                        <p className="text-gray-600 text-sm line-clamp-3">{item.description}</p>
                      </div>
                      <p className="text-gray-600 text-sm line-clamp-3">{item.description}</p>
                    </div>
                    <div className="px-4 py-2 bg-gray-50 border-t text-primary font-medium text-sm">
                      Подробнее &rarr;
                    </div>
                  </Link>
                ))
              ) : (
                <div className="col-span-full text-center text-gray-500 py-10">
                  {hasActiveFilters
                    ? 'По выбранным фильтрам ничего не найдено.'
                    : 'Оборудование не найдено.'}
                </div>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}