// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'

export default withNuxt({
  rules: {
    // CLAUDE.md : jamais de `any`
    '@typescript-eslint/no-explicit-any': 'error',
    // Les props optionnelles sont déjà typées par TypeScript (defineProps<...>()).
    'vue/require-default-prop': 'off',
    // La mise en forme est gérée par Prettier.
    'vue/html-self-closing': 'off',
  },
})
