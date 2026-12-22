import { useEffect, useState } from 'react';

/**
 * Не показывает индикатор загрузки, пока загрузка не длится дольше delay.
 * Убирает мелькание заглушки на быстрых ответах сервера.
 */
export function useDelayedLoading(loading: boolean, delay = 150): boolean {
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (!loading) {
      setShow(false);
      return;
    }

    const timer = setTimeout(() => setShow(true), delay);
    return () => clearTimeout(timer);
  }, [loading, delay]);

  return show;
}
