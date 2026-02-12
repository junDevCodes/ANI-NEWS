<script setup lang="ts">
import { computed, onMounted } from "vue";
import { useAdminDashboardStore } from "@/features/news-stats/model/adminDashboardStore";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { PieChart, BarChart, LineChart } from "echarts/charts";
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
} from "echarts/components";
import "echarts-wordcloud";

use([
  CanvasRenderer,
  PieChart,
  BarChart,
  LineChart,
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
]);

const store = useAdminDashboardStore();

onMounted(() => {
  store.fetchDashboard();
});

// ============================================
// Chart Options Computed Properties
// ============================================

// 1. Top Keywords Word Cloud Option
const wordCloudOption = computed(() => {
  return createWordCloudOption(store.dashboardData.top_keywords);
});

// 2. Trend Keywords Word Cloud Option
const trendWordCloudOption = computed(() => {
  return createWordCloudOption(store.dashboardData.trend_keywords);
});

// Helper for Word Cloud Options
const createWordCloudOption = (dataTokens: { keyword: string; count: number }[]) => {
  return {
    tooltip: { show: true },
    series: [
      {
        type: "wordCloud",
        shape: "circle",
        left: "center",
        top: "center",
        width: "90%",
        height: "90%",
        right: null,
        bottom: null,
        sizeRange: [12, 60],
        rotationRange: [-45, 90],
        rotationStep: 45,
        gridSize: 8,
        drawOutOfBound: false,
        textStyle: {
          fontFamily: "Inter, sans-serif",
          fontWeight: "bold",
          color: function () {
            return (
              "rgb(" +
              [
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
                Math.round(Math.random() * 160),
              ].join(",") +
              ")"
            );
          },
        },
        data: dataTokens.map((item) => ({
          name: item.keyword,
          value: item.count,
        })),
      },
    ],
  };
};

// 2. Category Pie Chart Option
const categoryPieOption = computed(() => {
  const data = Object.entries(store.dashboardData.category_counts).map(
    ([name, value]) => ({ name, value })
  );

  return {
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c} ({d}%)",
    },
    legend: {
      orient: "vertical",
      left: "left",
      itemWidth: 10,
      itemHeight: 10,
    },
    series: [
      {
        name: "Categories",
        type: "pie",
        radius: ["40%", "70%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: "#fff",
          borderWidth: 2,
        },
        label: {
          show: false,
          position: "center",
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: "bold",
          },
        },
        labelLine: {
          show: false,
        },
        data: data,
      },
    ],
  };
});

// 3. Hourly Distribution Line Chart Option
const hourlyLineOption = computed(() => {
  const rawData = store.dashboardData.hourly_distribution;
  // Sort keys to ensure time order
  const hours = Object.keys(rawData).sort((a, b) => Number(a) - Number(b));
  const values = hours.map((h) => rawData[h]);

  return {
    tooltip: {
      trigger: "axis",
    },
    xAxis: {
      type: "category",
      data: hours.map((h) => `${h}시`),
      boundaryGap: false,
    },
    yAxis: {
      type: "value",
    },
    grid: {
      top: "10%",
      left: "3%",
      right: "4%",
      bottom: "3%",
      containLabel: true,
    },
    series: [
      {
        name: "Articles",
        type: "line",
        smooth: true,
        data: values,
        areaStyle: {
          opacity: 0.3,
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "#3b82f6" },
              { offset: 1, color: "rgba(59,130,246,0.05)" },
            ],
          },
        },
        lineStyle: {
          width: 3,
          color: "#3b82f6",
        },
        itemStyle: {
          color: "#3b82f6",
        },
      },
    ],
  };
});

// 4. Source Counts Bar Chart Option
const sourceBarOption = computed(() => {
  const data = Object.entries(store.dashboardData.source_counts)
    .sort((a, b) => b[1] - a[1]) // simple sort desc
    .slice(0, 10); // top 10

  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
    },
    grid: {
      top: "5%",
      left: "3%",
      right: "4%",
      bottom: "3%",
      containLabel: true,
    },
    xAxis: {
      type: "value",
    },
    yAxis: {
      type: "category",
      data: data.map((d) => d[0]),
    },
    series: [
      {
        name: "Articles",
        type: "bar",
        data: data.map((d) => d[1]),
        itemStyle: {
          borderRadius: [0, 4, 4, 0],
          color: "#6366f1",
        },
        barWidth: "60%",
      },
    ],
  };
});

// Formatting Helpers
const formatDate = (dateStr: string) => {
  if (!dateStr) return "";
  const d = new Date(dateStr);
  return d.toLocaleDateString("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  });
};
</script>

<template>
  <div class="p-6 bg-gray-50 min-h-screen font-sans space-y-8">
    <!-- Header Section -->
    <header class="flex flex-col md:flex-row justify-between items-start md:items-center mb-8">
      <div>
        <h1 class="text-3xl font-bold text-gray-900 tracking-tight">
          Admin Dashboard
        </h1>
        <p class="text-sm text-gray-500 mt-1">
          실시간 뉴스 데이터 분석 리포트
        </p>
      </div>
      <div class="mt-4 md:mt-0 bg-white px-4 py-2 rounded-lg shadow-sm border border-gray-100 flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-green-500 animate-pulse"></span>
        <span class="text-sm font-medium text-gray-600">
          Updated: {{ formatDate(store.dashboardData.report_date) }}
        </span>
      </div>
    </header>

    <!-- Top Key Stats Row -->
    <div class="grid grid-cols-1 gap-6">
      <!-- Total Articles Card -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-md transition-shadow">
        <div class="flex items-center justify-between mb-4">
          <h3 class="text-sm font-semibold text-gray-400 uppercase tracking-wider">Total Articles</h3>
          <div class="p-2 bg-blue-50 rounded-lg">
            <svg class="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1h2a2 2 0 012 2v2a2 2 0 01-2 2h-2v5l-3 3-3-3m0-8h.01"></path>
            </svg>
          </div>
        </div>
        <div class="flex items-baseline gap-2">
          <span class="text-4xl font-extrabold text-gray-900">
            {{ store.dashboardData.total_articles.toLocaleString() }}
          </span>
          <span class="text-sm text-gray-500">건</span>
        </div>
        <div class="mt-4 text-xs text-gray-400">
          Collected today
        </div>
      </div>
    </div>

    <!-- Charts Layout Grid -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
      
      <!-- Top Keywords Word Cloud -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
        <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
          <span class="w-1 h-5 bg-indigo-500 rounded-full"></span>
          Top Keywords
        </h2>
        <div class="w-full h-[320px]">
          <v-chart class="chart" :option="wordCloudOption" autoresize />
        </div>
      </div>

      <!-- Trend Keywords Word Cloud -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
        <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
          <span class="w-1 h-5 bg-purple-500 rounded-full"></span>
          Trend Keywords
        </h2>
        <div class="w-full h-[320px]">
          <v-chart class="chart" :option="trendWordCloudOption" autoresize />
        </div>
      </div>

      <!-- Hourly Distribution -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
        <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
          <span class="w-1 h-5 bg-blue-500 rounded-full"></span>
          Hourly Article Distribution
        </h2>
        <div class="w-full h-[320px]">
          <v-chart class="chart" :option="hourlyLineOption" autoresize />
        </div>
      </div>

      <!-- Category Distribution -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
        <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
          <span class="w-1 h-5 bg-orange-500 rounded-full"></span>
          Category Distribution
        </h2>
        <div class="w-full h-[320px]">
          <v-chart class="chart" :option="categoryPieOption" autoresize />
        </div>
      </div>

       <!-- Source Distribution -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 min-h-[400px]">
        <h2 class="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
          <span class="w-1 h-5 bg-teal-500 rounded-full"></span>
          Top Sources
        </h2>
        <div class="w-full h-[320px]">
          <v-chart class="chart" :option="sourceBarOption" autoresize />
        </div>
      </div>
    
    </div>
  </div>
</template>

<style scoped>
.chart {
  height: 100%;
  width: 100%;
}
</style>
