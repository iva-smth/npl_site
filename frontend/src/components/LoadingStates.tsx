// frontend/src/components/LoadingStates.tsx

export function DetailPageSkeleton({ minHeight = 'min-h-[60vh]' }: { minHeight?: string }) {
  return (
    <div className={`container mx-auto px-4 py-8 ${minHeight}`}>
      <div className="animate-pulse space-y-4">
        <div className="h-4 w-1/3 bg-gray-100 rounded" />
        <div className="h-9 w-2/3 bg-gray-100 rounded" />
        <div className="h-64 w-full bg-gray-100 rounded-xl" />
        <div className="h-4 w-full bg-gray-100 rounded" />
        <div className="h-4 w-5/6 bg-gray-100 rounded" />
        <div className="h-4 w-4/6 bg-gray-100 rounded" />
      </div>
    </div>
  );
}

export function CardGridSkeleton({
  count = 6,
  cardHeight = 'h-80',
}: {
  count?: number;
  cardHeight?: string;
}) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6 animate-pulse min-h-[400px]">
      {[...Array(count)].map((_, index) => (
        <div key={index} className={`${cardHeight} bg-gray-100 rounded-xl`} />
      ))}
    </div>
  );
}

export function ListSkeleton({ count = 5, itemHeight = 'h-32' }: { count?: number; itemHeight?: string }) {
  return (
    <div className="space-y-4 animate-pulse min-h-[400px]">
      {[...Array(count)].map((_, index) => (
        <div key={index} className={`${itemHeight} bg-gray-100 rounded-xl w-full`} />
      ))}
    </div>
  );
}
