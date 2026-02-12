<script setup lang="ts">
import { computed } from "vue";

interface Props {
    name: string;
    filled?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
    filled: false,
});

const iconStyle = computed(() => ({
    fontVariationSettings: props.filled ? "'FILL' 1" : "'FILL' 0",
}));
</script>

<template>
    <span class="material-symbols-outlined block" :style="iconStyle">
        {{ props.name }}
    </span>
</template>