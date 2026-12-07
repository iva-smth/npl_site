// frontend/src/components/SearchHint.tsx
interface Props {
  query: string;
  usedQuery: string | null;
  isApproximate: boolean;
  onReset?: () => void;
}

export function SearchHint({ query, usedQuery, isApproximate, onReset }: Props) {
  if (!query.trim()) return null;
  if (!usedQuery && !isApproximate) return null;

  return (
    <div className="mb-4 px-4 py-2.5 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-900 flex flex-wrap items-center gap-2">
      {usedQuery ? (
        <span>
          Похоже, вы набрали текст в другой раскладке. Ищем по:{' '}
          <b className="font-semibold">«{usedQuery}»</b>
        </span>
      ) : (
        <span>
          Точных совпадений по «{query}» нет — показаны похожие результаты
        </span>
      )}
      {onReset && (
        <button
          type="button"
          onClick={onReset}
          className="ml-auto text-xs font-medium text-amber-800 hover:underline"
        >
          Очистить поиск
        </button>
      )}
    </div>
  );
}