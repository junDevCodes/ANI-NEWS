import { useChatStore } from "@/entities/chat/model/chatStore";
import { onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

export function useChatBootstrap() {
  const chatStore = useChatStore();
  const route = useRoute();
  const router = useRouter();
  const lastBootstrapKey = ref("");

  async function bootstrapFromRouteQuery(): Promise<void> {
    const routeParamId = route.params?.id;
    if (typeof routeParamId === "string" && routeParamId.trim().length > 0) {
      return;
    }

    const queryValue = route.query.q;
    if (typeof queryValue !== "string") return;

    const message = queryValue.trim();
    if (!message) return;

    const routeToken = typeof route.query.t === "string" ? route.query.t : "";
    const currentKey = `${message}::${routeToken}`;
    if (lastBootstrapKey.value === currentKey) return;
    lastBootstrapKey.value = currentKey;

    chatStore.startNewChat();
    await chatStore.sendMessageWithContent(message);

    const nextQuery = { ...route.query };
    delete nextQuery.q;
    delete nextQuery.t;
    await router.replace({ query: nextQuery });
  }

  onMounted(() => {
    void chatStore.loadSessions();
    void bootstrapFromRouteQuery();
  });

  watch(
    () => route.query.t,
    () => {
      void bootstrapFromRouteQuery();
    },
  );

  return {
    bootstrapFromRouteQuery,
  };
}
