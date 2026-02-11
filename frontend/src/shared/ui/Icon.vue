<script setup lang="ts">

interface Props {
    name: string;
}

const props = defineProps<Props>();
</script>

<template>
    <span class="material-symbols-outlined block">{{ props.name }}</span>
</template>