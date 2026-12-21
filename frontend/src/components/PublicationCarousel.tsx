import { useRef, useState } from 'react';
import type {
  MouseEvent as ReactMouseEvent,
  PointerEvent as ReactPointerEvent,
} from 'react';
import { Link } from 'react-router-dom';
import type { PublicationList } from '../types';

interface Props {
  publications: PublicationList[];
  employeeName: string;
}

export function PublicationCarousel({ publications, employeeName }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const drag = useRef({ startX: 0, scrollLeft: 0, moved: false, active: false });

  if (!publications || publications.length === 0) return null;

  const searchQuery = encodeURIComponent(employeeName);

  const getFullAuthors = (pub: PublicationList) => {
    const employeeNames = pub.authors_employees.map((emp) => emp.full_name);
    const externalAuthors = pub.external_authors
      ? pub.external_authors.split(',').map((s) => s.trim()).filter(Boolean)
      : [];
    return [...employeeNames, ...externalAuthors].join(', ');
  };

  const handlePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    // Только мышь: тач оставляем нативному overflow-x-auto свайпу.
    if (e.pointerType !== 'mouse') return;
    // Только левая кнопка.
    if (e.button !== 0) return;

    const target = e.target as HTMLElement;
    if (target.closest('a, button, [data-no-drag]')) {
      return;
    }

    const el = scrollRef.current;
    if (!el) return;

    drag.current = {
      startX: e.clientX,
      scrollLeft: el.scrollLeft,
      moved: false,
      active: true,
    };
    setIsDragging(true);
    el.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!drag.current.active) return;
    const el = scrollRef.current;
    if (!el) return;

    const dx = e.clientX - drag.current.startX;
    if (Math.abs(dx) > 3) drag.current.moved = true;
    el.scrollLeft = drag.current.scrollLeft - dx;
  };

  const handlePointerEnd = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!drag.current.active) return;
    drag.current.active = false;
    setIsDragging(false);

    const el = scrollRef.current;
    if (el?.hasPointerCapture(e.pointerId)) {
      el.releasePointerCapture(e.pointerId);
    }
  };

  const handleClickCapture = (e: ReactMouseEvent<HTMLDivElement>) => {
    if (drag.current.moved) {
      e.preventDefault();
      e.stopPropagation();
      drag.current.moved = false;
    }
  };

  /**
   * Гасим встроенный autoscroll браузера, который запускается
   * по нажатию средней кнопки мыши (button === 1) и мешает drag'у.
   */
  const handleMouseDown = (e: ReactMouseEvent<HTMLDivElement>) => {
    if (e.button === 1) e.preventDefault();
  };

  return (
    <div className="mt-8">
      <h3 className="text-xl font-bold mb-4 text-primary">Публикации</h3>

      <div
        ref={scrollRef}
        onMouseDown={handleMouseDown}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerEnd}
        onPointerCancel={handlePointerEnd}
        onLostPointerCapture={handlePointerEnd}
        onClickCapture={handleClickCapture}
        className={`publications-scroll flex gap-4 overflow-x-auto pb-3 select-none ${
          isDragging ? 'cursor-grabbing' : 'cursor-grab'
        }`}
      >
        {publications.map((pub) => (
          <div
            key={pub.id}
            className="shrink-0 w-72 bg-white border rounded-lg p-4 hover:shadow-md transition-shadow flex flex-col"
          >
            <span className="text-xs font-semibold text-blue-600 bg-blue-50 px-2 py-1 rounded mb-2 inline-block w-fit">
              {pub.year}
            </span>
            <h4 className="font-medium text-sm line-clamp-2 mb-2 h-10">
              {pub.title}
            </h4>
            <p className="text-xs text-gray-500 line-clamp-2 italic mb-3 flex-grow">
              {getFullAuthors(pub)}
            </p>
            
            {/* Кнопка "Подробнее" с атрибутом data-no-drag */}
            <Link
              // ВНИМАНИЕ: Замените pub.id на актуальный идентификатор оборудования, 
              // если в вашем типе PublicationList есть поле equipment_id или подобное.
              to={`/equipment/${pub.id}`}
              className="text-sm text-primary font-medium hover:underline select-none"
              data-no-drag="true"
            >
              Подробнее →
            </Link>
          </div>
        ))}

        <Link
          to={`/publications?search=${searchQuery}&search_in=authors`}
          className="snap-start shrink-0 w-72 flex items-center justify-center bg-primary text-white rounded-lg hover:bg-opacity-90 transition-colors font-medium"
          data-no-drag="true"
        >
          Все публикации сотрудника →
        </Link>
      </div>
    </div>
  );
}