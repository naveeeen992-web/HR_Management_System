export function hashString(s: string): number {
  let h = 7;
  for (let i = 0; i < s.length; i++) {
    h = (h * 31 + s.charCodeAt(i)) >>> 0;
  }
  return h;
}

export function formatInr(amount: number): string {
  return '₹' + Math.round(amount).toLocaleString('en-IN');
}

const OK_STATUSES = new Set([
  'Paid', 'Won', 'Filed', 'Done', 'Active', 'Accepted', 'Green', 'Up',
  'Approved', 'Verified', 'Healthy', 'Present', 'Joined', 'Issued',
  'Signed', 'Live', 'Resolved', 'Valid', 'Synced', 'Success', 'Auto-renew',
  'Eligible', 'Ready', 'OK',
]);

const WARN_STATUSES = new Set([
  'Sent', 'Pending', 'Amber', 'In Progress', 'Draft', 'Proposed', 'Upcoming',
  'Review', 'Degraded', 'Partial', 'Negotiation', 'Screened', 'Offered',
  'Expiring', 'Queued', 'Scheduled', 'Open', 'Medium',
]);

const BAD_STATUSES = new Set([
  'Overdue', 'Red', 'Down', 'Rejected', 'Expired', 'Critical', 'Blocked',
  'High', 'Missed', 'Lost', 'Failed', 'Offline',
]);

export type BadgeTone = 'ok' | 'wn' | 'bd' | '';

export function getBadgeTone(value: string): BadgeTone {
  if (OK_STATUSES.has(value)) return 'ok';
  if (WARN_STATUSES.has(value)) return 'wn';
  if (BAD_STATUSES.has(value)) return 'bd';
  return '';
}

export function sparklinePoints(seedLabel: string): string {
  let h = hashString(seedLabel);
  const pts: string[] = [];
  for (let i = 0; i < 10; i++) {
    h = (h * 1103515245 + 12345) >>> 0;
    const y = 26 - ((h >> 8) % 12) - i * 0.9;
    pts.push(`${i * 10},${y.toFixed(1)}`);
  }
  return pts.join(' ');
}

