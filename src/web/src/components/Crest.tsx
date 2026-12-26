import { useEffect, useState } from 'react';

const SIZES = { sm: 'w-5 h-5 text-[9px]', md: 'w-7 h-7 text-[10px]' };

export function Crest({
  transfermarktId,
  name,
  kind = 'team',
  size = 'sm',
}: {
  transfermarktId?: number | string | null;
  name: string;
  kind?: 'team' | 'league';
  size?: 'sm' | 'md';
}) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [transfermarktId, kind]);

  if (!transfermarktId || failed) {
    const initials = (name || '?').replace(/[^A-Za-z0-9\u4e00-\u9fff ]/g, '').trim().slice(0, 2).toUpperCase();
    return (
      <span
        className={`inline-flex shrink-0 items-center justify-center rounded-full bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 font-bold select-none ${SIZES[size]}`}
      >
        {initials || '?'}
      </span>
    );
  }

  const src =
    kind === 'team'
      ? `https://tmssl.akamaized.net/images/wappen/medium/${transfermarktId}.png`
      : `https://tmssl.akamaized.net/images/logo/medium/${String(transfermarktId).toLowerCase()}.png`;

  return (
    <img
      src={src}
      alt={name}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={`inline-block shrink-0 object-contain ${SIZES[size]}`}
    />
  );
}
