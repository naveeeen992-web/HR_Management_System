import { getBadgeTone } from '../utils/format';

export function Badge({ value }: { value: string }) {
  const tone = getBadgeTone(value);
  if (!tone) return <>{value}</>;
  return <span className={`bg ${tone}`}>{value}</span>;
}

