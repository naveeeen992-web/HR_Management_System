import type { AccessLevel, ModuleId, RoleName } from '../types/nuvamos';

export const ROLES: RoleName[] = [
  'Founder',
  'Admin',
  'Operations',
  'Finance',
  'Tech Lead',
  'Engineer',
  'Intern',
  'Auditor',
];

export const ROLE_LABELS: Record<RoleName, string> = {
  Founder: 'Founder / Director',
  Admin: 'Admin',
  Operations: 'Operations / PM',
  Finance: 'Finance',
  'Tech Lead': 'Tech Lead / Mentor',
  Engineer: 'Engineer',
  Intern: 'Intern',
  Auditor: 'External CA / Auditor',
};

export const PILLARS = [
  'Command & Growth',
  'People & Talent',
  'Finance & Governance',
  'Platform & Ops',
] as const;

export const RBAC_MODULES = [
  'Command Center',
  'Finance & GST',
  'Projects & R&D',
  'Internships',
  'HRMS & People',
  'CRM & Sales',
  'Grants & Legal',
  'IT & DevOps',
  'Knowledge Base',
  'Admin & Audit',
] as const;

export const INITIAL_ACCESS: Record<RoleName, AccessLevel[]> = {
  Founder: ['F', 'F', 'F', 'F', 'F', 'F', 'F', 'F', 'F', 'F'],
  Admin: ['F', 'F', 'F', 'F', 'F', 'F', 'F', 'F', 'F', 'F'],
  Operations: ['R', 'W', 'F', 'F', 'W', 'W', 'W', 'R', 'F', 'N'],
  Finance: ['R', 'F', 'R', 'R', 'R', 'R', 'W', 'R', 'W', 'R'],
  'Tech Lead': ['N', 'S', 'F', 'W', 'W', 'R', 'R', 'F', 'F', 'N'],
  Engineer: ['N', 'S', 'W', 'N', 'S', 'N', 'N', 'R', 'W', 'N'],
  Intern: ['N', 'S', 'W', 'S', 'S', 'N', 'N', 'S', 'R', 'N'],
  Auditor: ['N', 'R', 'N', 'N', 'R', 'N', 'R', 'N', 'N', 'R'],
};

export function getAccessLevel(
  matrix: Record<RoleName, AccessLevel[]>,
  role: RoleName,
  moduleId: ModuleId,
): AccessLevel {
  return matrix[role][moduleId - 1] ?? 'N';
}

export const ACCESS_META: Record<AccessLevel, { label: string; tone: 'ok' | 'wn' | 'bd' | '' }> = {
  F: { label: 'Full', tone: 'ok' },
  W: { label: 'Write', tone: 'wn' },
  R: { label: 'Read', tone: '' },
  S: { label: 'Self', tone: 'wn' },
  N: { label: 'None', tone: 'bd' },
};

