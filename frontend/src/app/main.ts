import { logError } from "@/shared/lib/logger";
import { VueQueryPlugin } from "@tanstack/vue-query";
import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import router from "./providers/router";
import { queryClient } from "@/shared/api/queryClient";
import "./styles/main.css";

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);
app.use(VueQueryPlugin, { queryClient });

app.config.errorHandler = (err, instance, info) => {
  logError("Vue 전역 오류가 발생했습니다.", {
    error: err instanceof Error ? err.message : String(err),
    component: instance?.$options?.name ?? "unknown",
    info,
  });
};

app.mount("#app");
