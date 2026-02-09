<script setup lang="ts">
interface Props {
  title: string
  description: string
}

defineProps<Props>()
</script>

<template>
  <main class="min-h-screen pt-20 px-6 flex items-center justify-center">
    <section class="max-w-xl w-full text-center rounded-2xl border border-slate-200 dark:border-slate-700 p-8 bg-white dark:bg-slate-900">
      <h1 class="text-2xl font-bold mb-3">{{ title }}</h1>
      <p class="text-slate-500 dark:text-slate-300">{{ description }}</p>
    </section>
  </main>
</template>
