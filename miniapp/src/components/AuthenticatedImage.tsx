import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { fetchAuthorizedBlob } from "../lib/apiClient";
import styles from "./AuthenticatedImage.module.css";

interface AuthenticatedImageProps {
  src: string;
  alt: string;
  className?: string;
}

/** Защищённые media-endpoint'ы требуют Bearer-токен, который обычный <img src> не отправляет. */
export function AuthenticatedImage({ src, alt, className }: AuthenticatedImageProps) {
  return <AuthenticatedImageRequest key={src} src={src} alt={alt} className={className} />;
}

function AuthenticatedImageRequest({ src, alt, className }: AuthenticatedImageProps) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [retry, setRetry] = useState(0);
  const [scale, setScale] = useState(1);
  const modal = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let active = true;
    let createdUrl: string | null = null;
    const controller = new AbortController();

    fetchAuthorizedBlob(src, controller.signal)
      .then((blob) => {
        if (!active) return;
        createdUrl = URL.createObjectURL(blob);
        setObjectUrl(createdUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      controller.abort();
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [src, retry]);

  useLayoutEffect(() => {
    const viewer = modal.current;
    if (!expanded || !viewer) return;
    const previousOverflow = document.body.style.overflow;
    viewer.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      viewer.close();
      document.body.style.overflow = previousOverflow;
    };
  }, [expanded]);

  if (failed) return <div className={styles.loadError} role="status">
    <p>Изображение не загрузилось</p>
    <button type="button" onClick={() => { setFailed(false); setObjectUrl(null); setRetry((value) => value + 1); }}>Повторить загрузку</button>
  </div>;
  if (!objectUrl) return <div aria-hidden="true" className={className}>Загрузка изображения…</div>;

  return (
    <>
      <button
        type="button"
        ref={trigger}
        className={styles.zoomTrigger}
        onClick={() => {setScale(1); setExpanded(true);}}
        aria-label={`Открыть изображение «${alt}» в полном размере`}
      >
        <img src={objectUrl} alt={alt} className={className} onError={() => { setFailed(true); setExpanded(false); }} />
        <span className={styles.zoomHint}>Нажмите, чтобы увеличить</span>
      </button>

      {expanded && (
        <dialog
          ref={modal}
          className={styles.backdrop}
          aria-label={alt}
          onClose={() => {
            if (modal.current?.open) return;
            setExpanded(false);
            trigger.current?.focus({ preventScroll: true });
          }}
          onClick={(event) => {
            if (event.target === event.currentTarget) event.currentTarget.close();
          }}
        >
          <button
            type="button"
            className={styles.closeButton}
            onClick={() => modal.current?.close()}
            aria-label="Закрыть изображение"
          >
            ×
          </button>
          <div className={styles.fullImageViewport}>
            <img
              src={objectUrl}
              alt={alt}
              className={styles.fullImage}
              style={{width: `${scale * 100}%`, maxWidth: "none"}}
              draggable={false}
            />
          </div>
          <div className={styles.zoomControls}>
            <button type="button" disabled={scale <= 1} onClick={() => setScale(value => Math.max(1, value - .5))} aria-label="Уменьшить">−</button>
            <button type="button" onClick={() => setScale(1)} aria-label="Исходный масштаб">{Math.round(scale * 100)}%</button>
            <button type="button" disabled={scale >= 4} onClick={() => setScale(value => Math.min(4, value + .5))} aria-label="Увеличить">+</button>
          </div>
        </dialog>
      )}
    </>
  );
}
