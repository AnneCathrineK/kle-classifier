<script setup lang="ts">
/** The recommended handlingsfacet, e.g. "P19 Godkendelser". */
defineProps<{ code: string; title?: string | null }>()
</script>

<template>
  <span class="action"
    >Handlingsfacet: <strong>{{ code }}</strong> {{ title }}</span
  >
</template>

<style scoped>
/* Plain text on purpose: with a border or background it looks like a button. */
.action {
  font-size: 0.9rem;
}
</style>
