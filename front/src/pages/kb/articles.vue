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
      <BHeader :title="__('Frequently asked questions')" />

      <div v-for="category in categories" class="mb-10">
        <article class="flex gap-0 items-stretch group relative mb-4">
          <div v-if="category.cover_image" class="w-32 h-24">
            <img
              class="w-full h-full rounded object-contain object-top"
              :src="category.cover_image"
            />
          </div>

          <div class="flex flex-col px-2 py-1 col-span-7 border-l-4">
            <div class="font-bold text-2xl truncate mb-1">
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
