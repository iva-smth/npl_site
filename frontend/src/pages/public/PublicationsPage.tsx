// frontend/src/pages/public/PublicationsPage.tsx
import { useCallback, useEffect, useMemo, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { PublicationCard } from '../../components/PublicationCard';
import { PublicationFilters, ALL_SEARCH_AREAS, type SearchArea,} from '../../components/PublicationFilters';
import { SearchHint } from '../../components/SearchHint';
import { ListSkeleton } from '../../components/LoadingStates';
import { useDelayedLoading } from '../../hooks/useDelayedLoading';
import { useSmartSearch } from '../../hooks/useSmartSearch';
import type { PublicationList } from '../../types';

export function PublicationsPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  // Читаем параметры из URL
  const authorId = searchParams.get('author_id');
  const yearFromParam = searchParams.get('year_from');
  const yearToParam = searchParams.get('year_to');
  const dirParam = searchParams.get('direction');
  const pageParam = searchParams.get('page');
  const orderingParam = searchParams.get('ordering');
  const searchParam = searchParams.get('search');
  const searchInParam = useMemo(() => {
    const raw = searchParams.get('search_in') || '';
    const parsed = raw
      .split(',')
      .map((s) => s.trim())
      .filter((s): s is SearchArea => ALL_SEARCH_AREAS.includes(s as SearchArea));

    // Пусто или выбраны все → дефолт (бэк ищет везде), в URL не пишем
    if (parsed.length === 0 || parsed.length === ALL_SEARCH_AREAS.length) {
      return '';
    }
    return ALL_SEARCH_AREAS.filter((a) => parsed.includes(a)).join(',');
  }, [searchParams]);

  const selectedAreas = useMemo<Set<SearchArea>>(() => {
    if (!searchInParam) return new Set(ALL_SEARCH_AREAS);
    return new Set(searchInParam.split(',') as SearchArea[]);
  }, [searchInParam]);

  // Формируем extraParams из URL-параметров
  const extraParams = useMemo(() => {
    const params: Record<string, string | number | null | undefined> = {};
    if (authorId) params.authors_employees = Number(authorId);
    if (yearFromParam) params.year_from = Number(yearFromParam);
    if (yearToParam) params.year_to = Number(yearToParam);
    if (dirParam) params.direction = Number(dirParam);
    if (pageParam) params.page = Number(pageParam);
    if (orderingParam) params.ordering = orderingParam;
    if (searchInParam) params.search_in = searchInParam;
    return params;
  }, [
    authorId,
    yearFromParam,
    yearToParam,
    dirParam,
    pageParam,
    orderingParam,
    searchInParam,
  ]);

  // Умный поиск через сервер
  const {
    data,
    loading,
    isFetching,
    error,
    query: searchQuery,
    setQuery: setSearchQuery,
    refetch,
  } = useSmartSearch<PublicationList>({
    endpoint: '/publications/search/',
    initialQuery: searchParam || '',
    extraParams,
  });

  const showInitialSkeleton = useDelayedLoading(loading && !data, 150);
  const searchUrlTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (searchUrlTimerRef.current) {
        clearTimeout(searchUrlTimerRef.current);
      }
    };
  }, []);

  // ====== Утилиты обновления URL ======
  const updateFilter = useCallback(
    (key: string, value: string | null) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value) next.set(key, value);
          else next.delete(key);
          next.delete('page'); // Сброс страницы при смене фильтра
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );

  const handleYearRangeChange = useCallback(
    (from: number | null, to: number | null) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (from) next.set('year_from', String(from));
          else next.delete('year_from');
          if (to) next.set('year_to', String(to));
          else next.delete('year_to');
          next.delete('page');
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );
  const handleAreasChange = useCallback(
    (areas: Set<SearchArea>) => {
      if (areas.size === ALL_SEARCH_AREAS.length) {
        // Все выбраны = дефолт, не засоряем URL
        updateFilter('search_in', null);
      } else {
        const ordered = ALL_SEARCH_AREAS.filter((a) => areas.has(a));
        updateFilter('search_in', ordered.join(','));
      }
    },
    [updateFilter],
  );

  /**
   * Единая точка изменения поискового запроса: обновляет и локальный
   * state useSmartSearch, и URL-параметр search за один такт.
   * Раньше это был useEffect (query → URL), который конфликтовал с
   * updateFilter при одновременной смене нескольких фильтров (см. тот
   * же баг в EquipmentPage).
   */
  const handleSearchChange = useCallback(
    (value: string) => {
      setSearchQuery(value);

      if (searchUrlTimerRef.current) {
        clearTimeout(searchUrlTimerRef.current);
        searchUrlTimerRef.current = null;
      }

      if (value.trim() === '') {
        updateFilter('search', null);
        return;
      }

      searchUrlTimerRef.current = setTimeout(() => {
        searchUrlTimerRef.current = null;
        updateFilter('search', value || null);
      }, 400);
    },
    [setSearchQuery, updateFilter],
  );

  // ====== Хендлеры ======
  const handlePageChange = (page: number) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set('page', String(page));
      return next;
    });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const getPageFromUrl = (url: string | null): number | null => {
    if (!url) return null;
    try {
      const u = new URL(url);
      return Number(u.searchParams.get('page'));
    } catch {
      return null;
    }
  };

  return (
    <div className="container mx-auto px-4 py-8 min-h-screen">
      <h1 className="text-3xl font-bold mb-8 text-primary">Публикации</h1>
      <div className="flex flex-col lg:flex-row gap-8">
        {/* Левая колонка: Фильтры */}
        <PublicationFilters
          selectedYearFrom={yearFromParam ? Number(yearFromParam) : null}
          selectedYearTo={yearToParam ? Number(yearToParam) : null}
          selectedDirId={dirParam ? Number(dirParam) : null}
          ordering={orderingParam}
          selectedAreas={selectedAreas}
          onYearFromChange={(v) => updateFilter('year_from', v ? String(v) : null)}
          onYearToChange={(v) => updateFilter('year_to', v ? String(v) : null)}
          onYearRangeChange={handleYearRangeChange}
          onDirChange={(v) => updateFilter('direction', v ? String(v) : null)}
          onOrderingChange={(v) => updateFilter('ordering', v)}
          onAreasChange={handleAreasChange}
        />

        {/* Правая колонка: Поиск и Список */}
        <main className="w-full lg:w-3/4">
          {/* Поле поиска */}
          <div className="mb-6 relative">
            <input
              type="text"
              placeholder="Поиск"
              value={searchQuery}
              onChange={(e) => handleSearchChange(e.target.value)}
              className="w-full pl-12 pr-10 py-3 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-shadow bg-white"
            />
            <svg
              className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
              />
            </svg>
            {searchQuery && (
              <button
                type="button"
                onClick={() => handleSearchChange('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                title="Очистить"
              >
                <svg
                  className="w-5 h-5"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={2}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M6 18L18 6M6 6l12 12"
                  />
                </svg>
              </button>
            )}
          </div>

          {/* Подсказка о раскладке / нечётком поиске */}
          <SearchHint
            query={searchQuery}
            usedQuery={data?.used_query || null}
            isApproximate={data?.is_approximate ?? false}
            onReset={() => handleSearchChange('')}
          />

          {isFetching && data && (
            <div className="mb-3 text-sm text-gray-400">Обновление результатов…</div>
          )}

          {error && data && (
            <div className="mb-4 flex items-center justify-between gap-3 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
              <span>Не удалось обновить результаты. Показаны предыдущие данные.</span>
              <button
                type="button"
                onClick={refetch}
                className="shrink-0 px-3 py-1 rounded-lg bg-amber-100 hover:bg-amber-200 font-medium"
              >
                Повторить
              </button>
            </div>
          )}

          {showInitialSkeleton ? (
            <ListSkeleton />
          ) : error && !data ? (
            <div className="text-center py-20 bg-gray-50 rounded-xl border border-dashed border-gray-300">
              <p className="text-gray-700 text-lg mb-4">{error}</p>
              <button
                type="button"
                onClick={refetch}
                className="px-4 py-2 bg-primary text-white rounded hover:bg-opacity-90"
              >
                Попробовать снова
              </button>
            </div>
          ) : data ? (
            <div className={isFetching ? 'opacity-60 transition-opacity' : 'transition-opacity'}>
              {data.results.length ? (
                <>
                  <div className="space-y-4 mb-8">
                    {data.results.map((pub) => (
                      <PublicationCard key={pub.id} pub={pub} />
                    ))}
                  </div>
                  {/* Пагинация */}
                  {(data.next || data.previous) && (
                    <div className="flex justify-center items-center gap-2 mt-8">
                      {data.previous && (
                        <button
                          onClick={() => {
                            const p = getPageFromUrl(data.previous);
                            if (p) handlePageChange(p);
                          }}
                          className="px-4 py-2 border rounded-lg hover:bg-gray-50 text-primary font-medium"
                        >
                          ← Назад
                        </button>
                      )}
                      <span className="text-sm text-gray-500 px-4">
                        Страница {pageParam || 1}
                      </span>
                      {data.next && (
                        <button
                          onClick={() => {
                            const p = getPageFromUrl(data.next);
                            if (p) handlePageChange(p);
                          }}
                          className="px-4 py-2 border rounded-lg hover:bg-gray-50 text-primary font-medium"
                        >
                          Далее →
                        </button>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-center py-20 bg-gray-50 rounded-xl border border-dashed border-gray-300">
                  <p className="text-gray-500 text-lg">Публикации не найдены</p>
                  <p className="text-gray-400 text-sm mt-2">
                    Попробуйте изменить параметры поиска или фильтрации
                  </p>
                </div>
              )}
            </div>
          ) : (
            <div className="min-h-[400px]" />
          )}
        </main>
      </div>
    </div>
  );
}