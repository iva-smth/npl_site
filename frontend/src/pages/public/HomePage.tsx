import { useCallback, useEffect, useState } from 'react';
import { coreApi } from '../../api/services/core';
import { DirectionSlider } from '../../components/Slider';
import { PublicationCarousel } from '../../components/PublicationCarousel';
import { useDelayedLoading } from '../../hooks/useDelayedLoading';
import type { HomeData } from '../../types';

export function HomePage() {
  const [data, setData] = useState<HomeData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHomeData = useCallback(() => {
    setLoading(true);
    setError(null);
    coreApi.getHomeData()
      .then((response) => {
        if (response.data) {
          setData(response.data);
        } else {
          setError('Получен пустой ответ от сервера');
        }
      })
      .catch((err: any) => {
        console.error('Ошибка загрузки данных главной страницы:', err);
        if (err.code === 'ERR_NETWORK') {
          setError('Не удалось соединиться с сервером. Убедитесь, что Django запущен на порту 8000.');
        } else if (err.response) {
          setError(`Ошибка сервера: ${err.response.status} ${err.response.statusText}`);
        } else {
          setError('Произошла неизвестная ошибка при загрузке.');
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadHomeData();
  }, [loadHomeData]);

  const showMainSkeleton = useDelayedLoading(loading && !data, 150);

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Герой-блок */}
      <section className="bg-primary text-white py-16 md:py-24">
        <div className="container mx-auto px-4 text-center">
          <h1 className="text-3xl md:text-5xl font-bold mb-6 leading-tight">
            Научно-производственная лаборатория<br />
            ИПЭПТ ТПУ
          </h1>
          <p className="text-lg md:text-xl text-blue-100 max-w-3xl mx-auto mb-8">
            Импульсно-пучковые, электроразрядные и плазменные технологии.
            Разработка, демонстрация и внедрение новых технологий взаимодействия
            импульсных потоков энергии с веществом.
          </p>
        </div>
      </section>

      {error && data && (
        <div className="container mx-auto px-4 pt-6">
          <div className="flex items-center justify-between gap-3 px-4 py-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
            <span>Не удалось обновить данные главной страницы. Показаны предыдущие данные.</span>
            <button
              type="button"
              onClick={loadHomeData}
              className="shrink-0 px-3 py-1 rounded-lg bg-amber-100 hover:bg-amber-200 font-medium"
            >
              Повторить
            </button>
          </div>
        </div>
      )}

      {showMainSkeleton ? (
        <section className="py-12 container mx-auto px-4 min-h-[500px]">
          <div className="animate-pulse space-y-8">
            <div className="h-8 w-1/3 bg-gray-100 rounded" />
            <div className="h-64 bg-gray-100 rounded-xl" />
            <div className="h-8 w-1/3 bg-gray-100 rounded" />
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {[0, 1, 2].map((index) => (
                <div key={index} className="h-48 bg-gray-100 rounded-xl" />
              ))}
            </div>
          </div>
        </section>
      ) : error && !data ? (
        <section className="container mx-auto px-4 py-16 min-h-[400px] flex flex-col items-center justify-center text-center">
          <h2 className="text-2xl font-bold text-red-600 mb-4">Ошибка загрузки</h2>
          <p className="text-gray-700 mb-4">{error}</p>
          <button
            type="button"
            onClick={loadHomeData}
            className="px-4 py-2 bg-primary text-white rounded hover:bg-opacity-90"
          >
            Попробовать снова
          </button>
        </section>
      ) : loading && !data ? (
        <div className="min-h-[500px]" />
      ) : !data ? (
        <div className="container mx-auto px-4 py-12 min-h-[400px] text-center text-gray-500">
          Нет данных
        </div>
      ) : (
        <>
          {/* Слайдер направлений исследований */}
          <section className="py-12 container mx-auto px-4">
            {data.slider_directions && data.slider_directions.length > 0 ? (
              <DirectionSlider directions={data.slider_directions} />
            ) : (
              <p className="text-gray-500 text-center">Информация о направлениях пока не добавлена.</p>
            )}
          </section>

          {/* Последние публикации */}
          <section className="py-12 bg-white border-t border-gray-100">
            <div className="container mx-auto px-4">
              {data.latest_publications && data.latest_publications.length > 0 ? (
                <PublicationCarousel
                  publications={data.latest_publications}
                  title="Последние публикации"
                  detailLinkBase="/publications"
                />
              ) : (
                <p className="text-gray-500 text-center">Публикации пока не добавлены.</p>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
