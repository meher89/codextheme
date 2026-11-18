// Formats de dates de l'interface (utilisés avec d(date, 'short')).
export default defineI18nConfig(() => ({
  datetimeFormats: {
    fr: {
      short: { day: 'numeric', month: 'long', year: 'numeric' },
    },
  },
}))
