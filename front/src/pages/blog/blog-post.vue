<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import { useCachedResource } from "@/composables/resource";
import { computed, nextTick, ref, watch } from "vue";

const props = defineProps<{
  postId: string;
}>();

const { data: post } = useCachedResource<any>(
  "bookings.ui.api.get_blog_post",
  computed(() => ({
    id: props.postId,
  })),
);
const div = ref();
const toc = ref(buildToc());

watch([post, div], () => {
  nextTick(() => (toc.value = buildToc()));
});

function buildToc() {
  return Array.from(_buildToc());
}

function* _buildToc() {
  if (!div.value || !post.value) return;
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
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="post" as="article">
      <BHeader :title="post.title"></BHeader>

      <template v-if="post.image" #intro>
        <img class="object-cover md:hidden max-h-[30vh] w-full" :src="post.image" />
      </template>

      <section v-if="post.image" class="max-md:hidden">
        <img class="rounded object-cover max-h-[50vh] w-full" :src="post.image" />
      </section>

      <div class="flex flex-wrap-reverse relative">
        <main class="flex-1 max-w-[70ch]">
          <div class="ql-editor" v-if="post.intro" v-html="post.intro" />
          <div
            class="ql-editor"
            v-if="post.content"
            v-html="post.content"
            ref="div"
          />
        </main>
        <nav
          v-if="toc?.length"
          class="flex flex-col items-center max-lg:hidden"
        >
          <div class="sticky top-0">
            <div class="font-semibold">Table des matières</div>

            <ul>
              <li
                :style="{ paddingLeft: t.level + 'ch' }"
                v-for="t in toc"
              >
                <a :href="'#' + t.id" class="group">
                  &para;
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
