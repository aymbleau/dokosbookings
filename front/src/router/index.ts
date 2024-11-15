import { createRouter, createWebHistory, RouteRecordRaw } from "vue-router";
import { useAuthStore } from "@/stores/auth";
import { useUserStore } from "@/stores/user";
import { useSelectedCustomer } from "@/composables/useCustomer";

// import { useScreenSize } from "@/composables/screen";
// const { isMobileView } = useScreenSize();

export const REDIRECT_PAGE = "/login?redirect-to=/bookings-ui";


// type the meta fields
declare module "vue-router" {
  interface RouteMeta {
    auth?: boolean;
    agent?: boolean;
    admin?: boolean;
    public?: boolean;
    onSuccessRoute?: string;
    parent?: string;
  }
}

const routes = [
  {
    path: "",
    name: "Home",
    component: () => import("@/pages/BRoot.vue"),
  },
  {
    path: "/category",
    name: "Categories",
    component: () => import("@/pages/resource/categories.vue"),
  },
  {
    path: "/category/:categoryId",
    name: "Category",
    props: true,
    component: () => import("@/pages/resource/category.vue"),
  },
  {
    path: "/resource/:resourceId",
    name: "Resource",
    props: true,
    component: () => import("@/pages/resource/resource.vue"),
  },
  {
    path: "/book",
    name: "Book",
    props: (route) => ({ u: route.query.u, r: route.query.r }),
    component: () => import("@/pages/resource/book.vue"),
  },
  {
    path: "/cart",
    name: "Cart",
    beforeEnter() {
      const url = new URL(window.location.origin);
      url.pathname = "/cart";
      url.searchParams.set("webshop_customer", useSelectedCustomer().value);
      window.location.replace(url.toString());
    }
  },
] as Readonly<RouteRecordRaw[]>;

export const router = createRouter({
  history: createWebHistory("/bookings-ui/"),
  routes,
});

// router.beforeEach(async (to, _, next) => {
//   const authStore = useAuthStore();

//   if (authStore.isLoggedIn) {
//     await authStore.init();
//   }

//   if (!authStore.isLoggedIn) {
//     window.location.href = REDIRECT_PAGE;
//   } else {
//     next();
//   }
// });
