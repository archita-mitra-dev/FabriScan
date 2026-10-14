export const NEU_DET_SAMPLE_TYPE = 'NEU-DET Steel Surface Sample';

const LEGACY_PART_TYPES = new Set([
  'Swift Outer Door Skin (Front LH)',
  'Swift Outer Door Skin (Front RH)',
  'Brezza Rear Quarter Panel RH',
  'Grand Vitara Hood Outer Sub-Assembly',
  'Dzire High-Tensile A-Pillar Inner',
  'Jimny Tailgate Outer Stamping',
]);

export function normalizeSampleType(partType: string): string {
  return LEGACY_PART_TYPES.has(partType) ? NEU_DET_SAMPLE_TYPE : partType;
}
