import { useEffect, useRef, useState, memo } from 'react';

type Props = {
  url: string;
  className?: string;
  preload?: 'none' | 'metadata';
};

function StableVideoImpl({ url, className, preload = 'metadata' }: Props) {
  const [src, setSrc] = useState<string | undefined>(url);
  const triedRef = useRef<number>(0);

  useEffect(() => {
    triedRef.current = 0;
    setSrc(url);
  }, [url]);

  return (
    <video
      controls
      playsInline
      crossOrigin="anonymous"
      src={src}
      className={className}
      preload={preload}
      onError={(e) => {
        if (triedRef.current < 2) {
          const t = `${url}${url.includes('?') ? '&' : '?'}t=${Date.now()}`;
          triedRef.current += 1;
          setSrc(t);
        } else {
          // 如果重试次数超过限制，确保最后一次尝试使用原始 URL（不带额外时间戳，或者保持原样）
          // 这里我们简单地回退到原始 URL
          setSrc(url);
        }
      }}
    />
  );
}

const StableVideo = memo(StableVideoImpl);
export default StableVideo;
