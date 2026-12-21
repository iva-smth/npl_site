import { useRef, useState } from 'react';
import type {
  MouseEvent as ReactMouseEvent,
  PointerEvent as ReactPointerEvent,
} from 'react';
import { Link } from 'react-router-dom';
import type { PublicationList } from '../types';

interface Props {
  publications: PublicationList[];
  employeeName?: string;
  title?: string;
  // Пропсы для гибкой настройки внешнего вида под разные страницы
  cardClassName?: string;
  containerClassName?: string;
  // Ссылка для кнопки "Подробнее". По умолчанию ведет на оборудование, как вы просили изначально.
  detailLinkBase?: string; 
}

export function PublicationCarousel({ 
  publications, 
  employeeName, 
  title = 'Публикации',
  cardClassName = "shrink-0 w-72 bg-white border rounded-lg p-4 hover:shadow-md transition-shadow flex flex-col",
  containerClassName = "publications-scroll flex gap-4 overflow-x-auto pb-3 select-none",
  detailLinkBase = "/publications"
}: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const drag = useRef({ startX: 0, scrollLeft: 0, moved: false, active: false });

  if (!publications || publications.length === 0) return null;

  const searchQuery = employeeName ? encodeURIComponent(employeeName) : '';
  const allPublicationsLink = employeeName 
    ? `/publications?search=${searchQuery}&search_in=authors`
    : '/publications';

  const getFullAuthors = (pub: PublicationList) => {
    const employeeNames = pub.authors_employees.map((emp) => emp.full_name);
    const externalAuthors = pub.external_authors
      ? pub.external_authors.split(',').map((s) => s.trim()).filter(Boolean)
      : [];
    return [...employeeNames, ...externalAuthors].join(', ');
  };

  const handlePointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== 'mouse') return;
    if (e.button !== 0) return;

    // Игнорируем драг, если нажали на ссылку или кнопку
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
    // Прямое изменение scrollLeft обеспечивает максимальную плавность без рывков snap-анимаций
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
      <h3 className={`font-bold mb-4 ${employeeName ? 'text-xl text-primary' : 'text-2xl text-gray-900 border-l-4 border-primary pl-4'}`}>
        {title}
      </h3>

      <div
        ref={scrollRef}
        onMouseDown={handleMouseDown}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerEnd}
        onPointerCancel={handlePointerEnd}
        onLostPointerCapture={handlePointerEnd}
        onClickCapture={handleClickCapture}
        className={`${containerClassName} ${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
      >
        {publications.map((pub) => (
          <div key={pub.id} className={cardClassName}>
            <span className="text-xs font-semibold text-blue-600 bg-blue-50 px-2 py-1 rounded mb-2 inline-block w-fit">
              {pub.year}
            </span>
            <h4 className="font-medium text-sm line-clamp-2 mb-2 h-10">
              {pub.title}
            </h4>
            <p className="text-xs text-gray-500 line-clamp-2 italic mb-3 flex-grow">
              {getFullAuthors(pub)}
            </p>
            
            <Link
              // Формируем ссылку: /equipment/{id} или /publications/{slug} в зависимости от пропса
              to={`${detailLinkBase}/${pub.slug || pub.id}`}
              className="text-sm text-primary font-medium hover:underline select-none inline-flex items-center"
              data-no-drag="true"
            >
              Подробнее
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor" className="w-3 h-3 ml-1">
                <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" />
              </svg>
            </Link>
          </div>
        ))}

        <Link
          to={allPublicationsLink}
          className={`snap-start shrink-0 flex items-center justify-center bg-primary text-white rounded-lg hover:bg-opacity-90 transition-colors font-medium ${
            cardClassName.includes('w-80') ? 'w-80 rounded-xl' : 'w-72'
          }`}
          data-no-drag="true"
        >
          {employeeName ? 'Все публикации сотрудника →' : 'Все публикации →'}
        </Link>
      </div>
    </div>
  );
}