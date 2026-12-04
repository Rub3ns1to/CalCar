/**
 * Reglas oficiales de distintivo ambiental de la DGT (España).
 */

export function calculateDgtLabel(year, fuel) {
  const y = Number(year);
  if (!Number.isFinite(y)) return 'C';

  if (fuel === 'Eléctrico') return '0';
  if (fuel === 'Híbrido') return 'ECO';

  if (fuel === 'Gasolina') {
    if (y >= 2006) return 'C';
    if (y >= 2000) return 'B';
    return 'Sin etiqueta';
  }

  // Diésel
  if (y >= 2014) return 'C';
  if (y >= 2006) return 'B';
  return 'Sin etiqueta';
}

export function getDgtBadgeInfo(label) {
  switch (label) {
    case '0':
      return { text: 'Etiqueta 0', cssClass: 'dgt-0' };
    case 'ECO':
      return { text: 'Etiqueta ECO', cssClass: 'dgt-eco' };
    case 'C':
      return { text: 'Etiqueta C', cssClass: 'dgt-c' };
    case 'B':
      return { text: 'Etiqueta B', cssClass: 'dgt-b' };
    default:
      return { text: 'Sin etiqueta', cssClass: 'dgt-none' };
  }
}
