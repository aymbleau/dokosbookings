<script setup lang="ts">
import { BHeader, BLayout, BLayoutPage, BRichCardBadge } from "@/dokos-ui";
import { useCachedResource } from "@/composables/resource";
import { computed, nextTick, ref, watch } from "vue";

const props = defineProps<{
  id: string;
}>();

const { data: article } = useCachedResource<any>(
  "bookings.ui.api.get_help_article",
  computed(() => ({
    id: props.id,
  })),
);
const div = ref();
const toc = ref(buildToc());

watch([article, div], () => {
  nextTick(() => (toc.value = buildToc()));
});

function buildToc() {
  return Array.from(_buildToc());
}

function* _buildToc() {
  if (!div.value || !article.value) return;
  const headings: Iterable<HTMLHeadingElement> =
    div.value.querySelectorAll("h1,h2,h3");
  for (const node of headings) {
    yield {
      level: +node.tagName.slice(1),
      text: node.textContent,
      id: node.id,
    };
  }
}

function getStatusColor(status: string) {
  switch (status) {
    case "orange":
      return "bg-orange-600"
    case "green":
      return "bg-green-600"
    case "red":
      return "bg-red-600"
    default:
      return "bg-gray-600"
  }
}
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="article" as="article">
      <BHeader :title="article.title" :back-to="{name: 'Articles'}">
        <BRichCardBadge :class="getStatusColor(article.level_class_color)">
          {{ article.level }}
        </BRichCardBadge>
      </BHeader>


      <div class="flex flex-wrap-reverse relative">
        <main class="flex-1 max-w-[70ch]">
          <div class="ql-editor prose-f" v-if="article.content" v-html="article.content" ref="div" />
        </main>
        <nav v-if="toc?.length" class="flex flex-col items-center max-lg:hidden">
          <div class="sticky top-0">
            <div class="font-semibold">{{ __("Table of contents") }}</div>

            <ul>
              <li :style="{ paddingLeft: t.level + 'ch' }" v-for="t in toc">
                <a :href="'#' + t.id" class="group">
                  <span class="group-hover:underline">
                    {{ t.text }}
                  </span>
                </a>
              </li>
            </ul>
          </div>
        </nav>
      </div>
    </BLayoutPage>
  </BLayout>
</template>
