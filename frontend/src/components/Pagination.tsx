// frontend/src/components/Pagination.tsx
export const PAGE_SIZE_OPTIONS = [15, 30, 45] as const;
export const DEFAULT_PAGE_SIZE = 15;
export type PageSize = (typeof PAGE_SIZE_OPTIONS)[number];

export function parsePageSize(value: string | null | undefined): PageSize {
  const parsed = Number(value);
  return (PAGE_SIZE_OPTIONS as readonly number[]).includes(parsed)
    ? (parsed as PageSize)
    : DEFAULT_PAGE_SIZE;
}

interface PaginationProps {
  page: number;
  totalPages: number;
  pageSize: number;
  totalCount?: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: PageSize) => void;
  className?: string;
}

const MAX_VISIBLE_PAGES = 10;

function getPageWindow(currentPage: number, totalPages: number): number[] {
  const count = Math.min(MAX_VISIBLE_PAGES, totalPages);
  if (totalPages <= count) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  let start = Math.max(1, currentPage - Math.floor(count / 2));
  let end = start + count - 1;
  if (end > totalPages) {
    end = totalPages;
    start = end - count + 1;
  }
  start = Math.max(1, start);

  return Array.from({ length: end - start + 1 }, (_, index) => start + index);
}

export function Pagination({
  page,
  totalPages,
  pageSize,
  totalCount,
  onPageChange,
  onPageSizeChange,
  className = '',
}: PaginationProps) {
  const safeTotalPages = Math.max(1, totalPages);
  const safePage = Math.min(Math.max(1, page), safeTotalPages);
  const pages = getPageWindow(safePage, safeTotalPages);

  return (
    <div
      className={`flex flex-wrap items-center justify-center gap-3 mt-8 ${className}`}
    >
      {totalCount !== undefined && (
        <span className="text-sm text-gray-500">
          Всего: {totalCount}
        </span>
      )}

      {onPageSizeChange && (
        <label className="flex items-center gap-2 text-sm text-gray-600">
          <span>На странице:</span>
          <select
            value={pageSize}
            onChange={(event) => onPageSizeChange(parsePageSize(event.target.value))}
            className="p-2 border rounded-lg bg-white focus:ring-2 focus:ring-primary outline-none text-sm"
          >
            {PAGE_SIZE_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      )}

      {safeTotalPages > 1 && (
        <div className="flex flex-wrap items-center justify-center gap-1">
          <button
            type="button"
            onClick={() => onPageChange(safePage - 1)}
            disabled={safePage <= 1}
            className="px-3 py-2 border rounded-lg hover:bg-gray-50 text-primary font-medium disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent"
            aria-label="Предыдущая страница"
          >
            ←
          </button>

          {pages.map((pageNumber) => (
            <button
              key={pageNumber}
              type="button"
              onClick={() => onPageChange(pageNumber)}
              aria-current={pageNumber === safePage ? 'page' : undefined}
              className={
                pageNumber === safePage
                  ? 'min-w-[2.5rem] px-3 py-2 rounded-lg bg-primary text-white font-medium'
                  : 'min-w-[2.5rem] px-3 py-2 border rounded-lg hover:bg-gray-50 text-primary font-medium'
              }
            >
              {pageNumber}
            </button>
          ))}

          <button
            type="button"
            onClick={() => onPageChange(safePage + 1)}
            disabled={safePage >= safeTotalPages}
            className="px-3 py-2 border rounded-lg hover:bg-gray-50 text-primary font-medium disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-transparent"
            aria-label="Следующая страница"
          >
            →
          </button>
        </div>
      )}

      {safeTotalPages > 1 && (
        <span className="text-sm text-gray-500 px-1">
          Страница {safePage} из {safeTotalPages}
        </span>
      )}
    </div>
  );
}
