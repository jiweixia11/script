import { useEffect, useRef, useState } from 'react';

type Props = {
  url: string;
  className?: string;
  preload?: 'none' | 'metadata' | 'auto';
};

export default function VideoPlayer({ url, className, preload = 'metadata' }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [src, setSrc] = useState<string>('');
  const [duration, setDuration] = useState<number>(0);
  const [maxTime, setMaxTime] = useState<number>(1);
  const [bufferEnd, setBufferEnd] = useState<number>(0);
  const [current, setCurrent] = useState<number>(0);
  const [playing, setPlaying] = useState<boolean>(false);
  const [dragging, setDragging] = useState<boolean>(false);
  const [wasPlaying, setWasPlaying] = useState<boolean>(false);
  const [retryTs, setRetryTs] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<boolean>(false);
  const triedRef = useRef<number>(0);

  useEffect(() => {
    setRetryTs(null);
    setLoadError(false);
    triedRef.current = 0;
    setSrc(url);
  }, [url]);

  useEffect(() => {
    const el = videoRef.current;
    if (!el) return;
    const handleLoaded = () => {
      const dur = Number.isFinite(el.duration) ? el.duration : 0;
      setDuration(dur);
      const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
      setMaxTime(Math.max(1, dur || seekEnd || 1));
    };
    const handleDurationChange = () => {
      const dur = Number.isFinite(el.duration) ? el.duration : 0;
      setDuration(dur);
      const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
      setMaxTime(Math.max(1, dur || seekEnd || 1));
    };
    const handleProgress = () => {
      const seekEnd = el.seekable && el.seekable.length ? el.seekable.end(0) : 0;
      if (seekEnd) {
        setBufferEnd(seekEnd);
        setMaxTime(Math.max(1, duration || seekEnd));
      }
    };
    const handleTime = () => {
      if (!dragging) setCurrent(el.currentTime || 0);
    };
    const handleEnded = () => {
      setPlaying(false);
      setCurrent(0);
    };
    el.addEventListener('loadedmetadata', handleLoaded);
    el.addEventListener('durationchange', handleDurationChange);
    el.addEventListener('progress', handleProgress);
    el.addEventListener('timeupdate', handleTime);
    el.addEventListener('ended', handleEnded);
    return () => {
      el.removeEventListener('loadedmetadata', handleLoaded);
      el.removeEventListener('durationchange', handleDurationChange);
      el.removeEventListener('progress', handleProgress);
      el.removeEventListener('timeupdate', handleTime);
      el.removeEventListener('ended', handleEnded);
    };
  }, [videoRef.current, dragging, duration]);

  const togglePlay = () => {
    const el = videoRef.current;
    if (!el) return;
    if (playing) {
      el.pause();
      setPlaying(false);
    } else {
      // 检查 readyState，如果未就绪则重新加载
      if (el.readyState === 0 || el.networkState === 3 || el.error) {
        try { 
          el.load(); 
        } catch (e) {
          console.error("Video load failed:", e);
        }
      }
      el.play().then(() => setPlaying(true)).catch((e) => {
        console.error("Play failed:", e);
        // 如果播放失败且报错是 AbortError，尝试重新加载
        if (e.name === "AbortError" || e.name === "NotSupportedError") {
             try {
                 el.load();
                 el.play().then(() => setPlaying(true)).catch(() => {});
             } catch {}
        }
      });
    }
  };

  const onSeekCommit = (v: number) => {
    const el = videoRef.current;
    if (!el) return;
    const clamped = Math.max(0, Math.min(v, Math.max(1, maxTime)));
    el.currentTime = clamped;
    setCurrent(clamped);
    if (playing) {
      el.play().catch(() => {});
    }
  };
  const onSeekChange = (v: number) => {
    const clamped = Math.max(0, Math.min(v, Math.max(1, maxTime)));
    setCurrent(clamped);
  };

  const fmt = (s: number) => {
    const safe = Number.isFinite(s) ? s : 0;
    const mm = Math.floor(safe / 60);
    const ss = Math.floor(safe % 60);
    return `${mm}:${ss.toString().padStart(2, '0')}`;
  };

  return (
    <div className={className}>
      <video
        ref={videoRef}
        key={src} // Add key to force remount on source change
        src={retryTs ? `${src}${src.includes('?') ? '&' : '?'}t=${retryTs}` : src}
        className="w-full h-full rounded-md hidden"
        preload={preload}
        playsInline
        crossOrigin="anonymous"
        onError={(e) => {
          const target = e.target as HTMLVideoElement;
          console.warn("Video load error for:", src, target.error);
          if (triedRef.current < 2) {
            triedRef.current += 1;
            // Add timestamp to force reload
            setTimeout(() => setRetryTs(Date.now()), 100);
          } else {
            setLoadError(true);
          }
        }}
      />
      <div className="flex items-center gap-3">
        <button
          onClick={togglePlay}
          className="px-2 py-1 rounded bg-dark-700 text-gray-200 hover:bg-dark-600 text-xs"
        >
          {playing ? '暂停' : '播放'}
        </button>
        <div className="relative flex-1">
          <div className="absolute left-0 right-0 top-1/2 -translate-y-1/2 h-1 bg-dark-700 rounded">
            <div
              className="h-1 bg-dark-500 rounded"
              style={{
                width: `${Math.min(100, Math.max(0, (bufferEnd / Math.max(1, maxTime)) * 100))}%`,
              }}
            />
          </div>
          <input
            type="range"
            min={0}
            max={Math.max(1, maxTime)}
            step={0.1}
            value={Math.min(current, Math.max(1, maxTime))}
            onChange={(e) => onSeekChange(parseFloat(e.target.value))}
            onInput={(e) => onSeekChange(parseFloat((e.target as HTMLInputElement).value))}
            onMouseDown={() => {
              setWasPlaying(playing);
              const el = videoRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onMouseUp={(e) => {
              setDragging(false);
              onSeekCommit(parseFloat((e.target as HTMLInputElement).value));
              const el = videoRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            onTouchStart={() => {
              setWasPlaying(playing);
              const el = videoRef.current;
              if (el && playing) {
                el.pause();
                setPlaying(false);
              }
              setDragging(true);
            }}
            onTouchEnd={(e) => {
              setDragging(false);
              const target = e.target as HTMLInputElement;
              onSeekCommit(parseFloat(target.value));
              const el = videoRef.current;
              if (el && wasPlaying) {
                el.play().then(() => setPlaying(true)).catch(() => {});
              }
            }}
            className="relative z-10 w-full accent-accent-primary appearance-none bg-transparent"
          />
        </div>
        <span className="text-xs text-gray-400">{fmt(current)} / {fmt(maxTime)}</span>
      </div>
      {loadError && (
        <div className="mt-2 text-xs text-red-400">视频不可用</div>
      )}
    </div>
  );
}
