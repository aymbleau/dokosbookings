<script setup lang="ts">
import BCoverButton from "@/components/BCoverButton.vue";
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BRichCard from "@/components/BRichCard.vue";
import BRichCardBadge from "@/components/BRichCardBadge.vue";
import BProfileMeta from "@/components/widgets/BProfileMeta.vue";
import { formatDate } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";

const { data: posts } = useCachedResource<any[]>(
  "bookings.ui.api.list_blog_posts",
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Blog" />

      <article v-if="posts?.[0]" class="grid grid-cols-12 gap-6 items-center group relative">
        <img
          v-if="posts[0].cover_image"
          class="aspect-video rounded shadow-lg object-cover object-top col-span-5 transform transition-transform duration-200 group-hover:scale-105"
          :src="posts[0].cover_image"
        />

        <div class="flex flex-col px-4 py-1 col-span-7">
          <div class="font-semibold text-xl truncate mb-1">
            {{ posts[0].title }}
          </div>
          <BProfileMeta
            label="Author"
            icon="user"
            :value="posts[0].full_name"
          />
          <BProfileMeta
            label="Published On"
            icon="calendar"
            :value="formatDate(new Date(posts[0].published_on))"
          />
        </div>

        <BCoverButton :to="{ name: 'Blog Post', params: { postId: posts[0].route } }" />
      </article>

      <BLayoutBasicGrid v-if="posts?.length > 1">
        <BRichCard
          :title="post.title"
          :subtitle="post.full_name"
          :image="post.cover_image"
          :to="{ name: 'Blog Post', params: { postId: post.route } }"
          v-for="post in posts.slice(1)"
        >
          <template #chips>
            <BRichCardBadge>
              <BProfileMeta
                label="Published On"
                icon="calendar"
                :value="formatDate(new Date(post.published_on))"
              />
            </BRichCardBadge>
          </template>

          <p
            v-if="post.content"
            class="m-2 mt-0 text-sm max-h-16 overflow-hidden overflow-ellipsis line-clamp-4"
          >
            {{ post.content }}
          </p>
        </BRichCard>
      </BLayoutBasicGrid>
    </BLayoutPage>
  </BLayout>
</template>
