<script setup lang="ts">
import { useCachedResource } from "@/composables/resource";
import { BHeader, BLayout, BLayoutGrid, BLayoutPage, BRichCard, BRichCardBadge } from "@/dokos-ui";

const { data: categories } = useCachedResource<any[]>(
  "bookings.ui.api.get_help_articles",
);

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
    <BLayoutPage>
      <BHeader title="Questions Fréquentes" />

      <div v-for="category in categories" class="mb-10">
        <article class="grid grid-cols-12 gap-6 items-center group relative mb-5">
          <div v-if="category.cover_image" class="w-full h-full aspect-[2] col-span-5">
            <img
              class="w-full h-full rounded shadow-lg object-cover object-top transform transition-transform duration-200 group-hover:scale-105"
              :src="category.cover_image" />
          </div>

          <div class="flex flex-col px-4 py-1 col-span-7">
            <div class="font-semibold text-xl truncate mb-1">
              {{ category.category_name }}
            </div>
            <p v-if="category.category_description" v-html="category.category_description"></p>
          </div>
        </article>

        <BLayoutGrid v-if="category.articles?.length">
          <BRichCard :title="article.title" :hideTop="true" :to="{ name: 'Article', params: { id: article.name } }"
            v-for="article in category.articles">
            <template #subtitle>
              <div class="flex">
                <BRichCardBadge :class="getStatusColor(article.level_class_color)">
                  {{ article.level }}
                </BRichCardBadge>
              </div>
            </template>
          </BRichCard>
        </BLayoutGrid>
      </div>
    </BLayoutPage>
  </BLayout>
</template>
