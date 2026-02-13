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
    <span
        class="material-symbols-outlined icon-glyph block select-none"
        :style="iconStyle"
        :data-icon-name="props.name"
    >
        {{ props.name }}
    </span>
</template>

<style scoped>
.icon-glyph {
    font-family: "Material Symbols Outlined";
    font-style: normal;
    font-weight: 400;
    line-height: 1;
    letter-spacing: normal;
    text-transform: none;
    white-space: nowrap;
    direction: ltr;
    font-feature-settings: "liga";
    -webkit-font-smoothing: antialiased;
}
</style>
