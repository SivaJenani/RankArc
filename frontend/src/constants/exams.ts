export const EXAM_GROUPS = [
  {
    label: 'Tamil Nadu — TNPSC',
    exams: [
      'TNPSC', 'TNPSC Group 1', 'TNPSC Group 1B / 1C',
      'TNPSC Group 2', 'TNPSC Group 2A', 'TNPSC Group 3',
      'TNPSC Group 3A', 'TNPSC Group 4', 'TNPSC Combined Technical Services',
    ],
  },
  {
    label: 'All India — UPSC',
    exams: ['UPSC', 'UPSC Civil Services', 'UPSC Indian Forest Service',
      'UPSC NDA', 'UPSC CDS', 'UPSC CAPF'],
  },
  {
    label: 'All India — SSC',
    exams: ['SSC', 'SSC CGL', 'SSC CHSL', 'SSC MTS', 'SSC CPO',
      'SSC GD', 'SSC JE', 'SSC Stenographer', 'SSC Selection Post'],
  },
  {
    label: 'All India — Railways',
    exams: ['RRB NTPC', 'RRB Group D', 'RRB ALP', 'RRB JE'],
  },
  {
    label: 'All India — Banking and insurance',
    exams: ['IBPS PO', 'IBPS Clerk', 'IBPS SO', 'IBPS RRB',
      'SBI PO', 'SBI Clerk', 'RBI Grade B', 'LIC AAO'],
  },
  {
    label: 'All India — Entrance and eligibility',
    exams: ['NEET UG', 'JEE Main', 'JEE Advanced', 'CUET UG',
      'CUET PG', 'UGC NET', 'CSIR UGC NET', 'GATE', 'CTET'],
  },
] as const;

export const isListedExam = (exam: string) =>
  EXAM_GROUPS.some((group) => group.exams.some((name) => name === exam));
