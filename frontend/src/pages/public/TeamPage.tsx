// frontend/src/pages/public/TeamPage.tsx
import { useEffect, useState, useMemo, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { directionsApi } from '../../api/services/directions';
import { EmployeeCard } from '../../components/EmployeeCard';
import { TeamFilterTree } from '../../components/TeamFilterTree';
import { SearchHint } from '../../components/SearchHint';
import { useSmartSearch } from '../../hooks/useSmartSearch';
import type { Employee, ResearchDirection } from '../../types';

export function TeamPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  // Читаем параметры из URL
  const searchParam = searchParams.get('search') || '';
  const directionParam = searchParams.get('direction');
  const groupParam = searchParams.get('group');

  // Фильтры (из URL)
  const selectedDirId = directionParam ? Number(directionParam) : null;
  const selectedGroupId = groupParam ? Number(groupParam) : null;

  const [directions, setDirections] = useState<ResearchDirection[]>([]);
  const [loading, setLoading] = useState(true);

  // Формируем extraParams из фильтров
  const extraParams = useMemo(() => {
    const params: Record<string, string | number | null | undefined> = {};
    if (selectedDirId !== null) params.direction = selectedDirId;
    if (selectedGroupId !== null) params.group = selectedGroupId;
    return params;
  }, [selectedDirId, selectedGroupId]);

  // Умный поиск через сервер
  const {
    data: searchData,
    loading: searchLoading,
    query: searchQuery,
    setQuery: setSearchQuery,
  } = useSmartSearch<Employee>({
    endpoint: '/employees/search/',
    initialQuery: searchParam,
    extraParams,
  });

  // Загрузка направлений
  useEffect(() => {
    directionsApi
      .getAll()
      .then((res) => {
        if (res.data?.results) setDirections(res.data.results);
      })
      .catch((err) => console.error('Ошибка загрузки направлений:', err))
      .finally(() => setLoading(false));
  }, []);

  // Синхронизация поиска с URL
  useEffect(() => {
    const currentSearch = searchParams.get('search') || '';
    if (currentSearch !== searchQuery) {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (searchQuery) next.set('search', searchQuery);
        else next.delete('search');
        return next;
      });
    }
  }, [searchQuery, searchParams, setSearchParams]);

  // Фильтрация результатов поиска
  const filteredResults = searchData?.results || [];

  // Обновление URL при смене фильтров
  const updateFilter = useCallback(
    (key: string, value: string | null) => {
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      });
    },
    [setSearchParams]
  );

  const handleDirSelect = (id: number | null) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      if (id !== null) next.set('direction', String(id));
      else next.delete('direction');
      next.delete('group'); // Сбрасываем группу атомарно
      return next;
    });
  };

  const handleGroupSelect = (dirId: number, groupId: number) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set('direction', String(dirId));
      next.set('group', String(groupId));
      return next;
    });
  };

  const handleMobileSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value;
    if (val === 'all') {
      handleDirSelect(null);
    } else if (val.startsWith('group-')) {
      const gId = Number(val.split('-')[1]);
      const parentDir = directions.find((d) => d.groups?.some((g) => g.id === gId));
      if (parentDir) handleGroupSelect(parentDir.id, gId);
    } else if (val.startsWith('dir-')) {
      handleDirSelect(Number(val.split('-')[1]));
    }
  };

  return (
    <div className="container mx-auto px-4 py-8 min-h-screen">
      <h1 className="text-3xl font-bold mb-8 text-primary">Команда лаборатории</h1>
      <div className="flex flex-col lg:flex-row gap-8">
        {/* ЛЕВАЯ КОЛОНКА */}
        <aside className="w-full lg:w-1/4 shrink-0">
          <div className="block lg:hidden mb-6">
            <select
              value={
                selectedGroupId
                  ? `group-${selectedGroupId}`
                  : selectedDirId
                  ? `dir-${selectedDirId}`
                  : 'all'
              }
              onChange={handleMobileSelect}
              className="w-full p-3 border rounded-lg bg-white focus:ring-2 focus:ring-primary outline-none shadow-sm"
            >
              <option value="all">Все сотрудники</option>
              {directions.map((dir) => (
                <optgroup key={dir.id} label={dir.title}>
                  <option value={`dir-${dir.id}`}>Всё направление</option>
                  {dir.groups?.map((group) => (
                    <option key={group.id} value={`group-${group.id}`}>
                      {group.title}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>

          <div className="hidden lg:block bg-white p-5 rounded-xl shadow-sm border border-gray-100 sticky top-24">
            <h3 className="font-semibold text-gray-900 mb-4 uppercase tracking-wider text-xs">
              Структура
            </h3>
            <TeamFilterTree
              directions={directions}
              selectedDirId={selectedDirId}
              selectedGroupId={selectedGroupId}
              onDirChange={handleDirSelect}
              onGroupChange={handleGroupSelect}
            />
          </div>
        </aside>

        {/* ПРАВАЯ КОЛОНКА */}
        <main className="w-full lg:w-3/4">
          <div className="mb-6 relative">
            <input
              type="text"
              placeholder="Поиск по имени или должности..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-12 pr-10 py-3 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-shadow"
            />
            <svg
              className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                title="Очистить"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            )}
          </div>

          <SearchHint
            query={searchQuery}
            usedQuery={searchData?.used_query || null}
            isApproximate={searchData?.is_approximate || false}
            onReset={() => setSearchQuery('')}
          />

          {loading || searchLoading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6 animate-pulse min-h-[400px]">
              {[...Array(6)].map((_, i) => (
                <div key={i} className="h-80 bg-gray-100 rounded-xl" />
              ))}
            </div>
          ) : filteredResults.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6">
              {filteredResults.map((emp) => (
                <EmployeeCard key={emp.id} employee={emp} />
              ))}
            </div>
          ) : (
            <div className="text-center py-20 bg-gray-50 rounded-xl border border-dashed border-gray-300 min-h-[400px] flex flex-col items-center justify-center gap-2">
              <p className="text-gray-500 text-lg">Сотрудники не найдены</p>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}