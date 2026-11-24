#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include <time.h>

// Structure to save an edge (u, v) in the graph
typedef struct {
    int u, v;
} Edge;

// Comparating function for THE qsort (sort u first, then by v)
int compare_edges(const void* a, const void* b) {
    Edge* ea = (Edge*)a;
    Edge* eb = (Edge*)b;
    if (ea->u != eb->u) return ea->u - eb->u;
    return ea->v - eb->v;
}

// Function reads edges from a file, ignoring comments and self-loops, and stores them in an array of Edge structures.
void read_graph(const char* filename, int* num_nodes, int* num_edges, Edge** edges) {
    FILE* file = fopen(filename, "r");
    if (!file) {
        perror("Errror while opening the file :(");
        exit(EXIT_FAILURE);
    }

    int capacity = 10000;
    *num_edges = 0;
    *edges = (Edge*)malloc(capacity * sizeof(Edge));
    int max_node = -1;
    int u, v;

	// Read lines, ignoring comments (#) or empty lines
    char line[256];
    while (fgets(line, sizeof(line), file)) {
        if (line[0] == '#' || line[0] == '\n' || line[0] == '\r') continue;
        if (sscanf(line, "%d %d", &u, &v) == 2) {
            // Rimuove self-loop
            if (u == v) continue; 
            
            if (*num_edges >= capacity) {
                capacity *= 2;
                *edges = (Edge*)realloc(*edges, capacity * sizeof(Edge));
            }
            (*edges)[*num_edges].u = u;
            (*edges)[*num_edges].v = v;
            (*num_edges)++;
            if (u > max_node) max_node = u;
            if (v > max_node) max_node = v;
        }
    }
    fclose(file);
    *num_nodes = max_node + 1; 	// Assuming 0-based indexing, the number of nodes is max_node + 1
}

// Removes duplicates and redundant edges (u > v) to create a simple graph
int preprocess_edges(int num_edges, Edge* edges) {
    // Sort first by u, then by v
    qsort(edges, num_edges, sizeof(Edge), compare_edges);

    int unique_count = 0;
    for (int i = 0; i < num_edges; i++) {
        // Normalize the edge: u should be < v
        int u = edges[i].u < edges[i].v ? edges[i].u : edges[i].v;
        int v = edges[i].u < edges[i].v ? edges[i].v : edges[i].u;
        
        // Skip duplicates
        if (unique_count > 0 && edges[unique_count - 1].u == u && edges[unique_count - 1].v == v) {
            continue;
        }
        edges[unique_count].u = u;
        edges[unique_count].v = v;
        unique_count++;
    }
    return unique_count;
}

// Constructs the CSR matrix for a directed graph (u -> v, with u < v)
void build_csr(int num_nodes, int num_edges, Edge* edges, int** row_ptr, int** col_idx) {
    *row_ptr = (int*)calloc(num_nodes + 1, sizeof(int));
    *col_idx = (int*)malloc(num_edges * sizeof(int));

    // 1. Count the degrees (out-degree)
    for (int i = 0; i < num_edges; i++) {
        (*row_ptr)[edges[i].u + 1]++;
    }

    // 2. Prefix sum per row_ptr
    for (int i = 0; i < num_nodes; i++) {
        (*row_ptr)[i + 1] += (*row_ptr)[i];
    }

    // 3. Fill col_idx (neighbors are already sorted because we did qsort)
    int* current_pos = (int*)malloc(num_nodes * sizeof(int));
    for (int i = 0; i < num_nodes; i++) current_pos[i] = (*row_ptr)[i];

    for (int i = 0; i < num_edges; i++) {
        int u = edges[i].u;
        int v = edges[i].v;
        (*col_idx)[current_pos[u]++] = v;
    }
    free(current_pos);
}

// Two-pointer intersection function to count common neighbors
long long intersect_neighborhoods(int start1, int end1, int* col_idx, int start2, int end2) {
    long long count = 0;
    int i = start1;
    int j = start2;

    while (i < end1 && j < end2) {
        int node1 = col_idx[i];
        int node2 = col_idx[j];
        if (node1 == node2) {
            count++;
            i++;
            j++;
        } else if (node1 < node2) {
            i++;
        } else {
            j++;
        }
    }
    return count;
}

// Main counting function (Serial)
long long count_triangles(int num_nodes, int* row_ptr, int* col_idx) {
    long long total_triangles = 0;

    // For each node u
    for (int u = 0; u < num_nodes; u++) {
        int start_u = row_ptr[u];
        int end_u = row_ptr[u + 1];

        // For each neighbor v of u (only if v > u, thanks to the orientation)
        for (int i = start_u; i < end_u; i++) {
            int v = col_idx[i];
            
            int start_v = row_ptr[v];
            int end_v = row_ptr[v + 1];

            // Count common neighbors between N(u) and N(v)
            total_triangles += intersect_neighborhoods(start_u, end_u, col_idx, start_v, end_v);
        }
    }
    return total_triangles;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        printf("Uso: %s <file_archi.txt>\n", argv[0]);
        return 1;
    }

    const char* filename = argv[1];
    int num_nodes = 0;
    int num_edges = 0;
    Edge* edges = NULL;

    printf("--- Serial Triangle Counting ---\n");
    
	// 1. Read graph
    clock_t start = clock();
    read_graph(filename, &num_nodes, &num_edges, &edges);
    printf("Grafo letto: %d nodi (max ID), %d archi grezzi.\n", num_nodes, num_edges);

    // 2. Preprocessing (Cleaning & Sorting)
    int unique_edges = preprocess_edges(num_edges, edges);
    printf("Archi unici e senza self-loop: %d\n", unique_edges);
    clock_t end_read = clock();

    // 3. Constructing CSR
    int* row_ptr = NULL;
    int* col_idx = NULL;
    build_csr(num_nodes, unique_edges, edges, &row_ptr, &col_idx);
    clock_t end_csr = clock();

    // 4. # of triangles
    long long triangles = count_triangles(num_nodes, row_ptr, col_idx);
    clock_t end_count = clock();

	// 5. Print results and timing
    double time_read = ((double)(end_read - start)) / CLOCKS_PER_SEC;
    double time_csr = ((double)(end_csr - end_read)) / CLOCKS_PER_SEC;
    double time_count = ((double)(end_count - end_csr)) / CLOCKS_PER_SEC;

    printf("\n--- RESULTS ---\n");
    printf("Number of  Triangles : %lld\n", triangles);
    printf("\n--- TIMING ---\n");
    printf("Reading & Preprocessing: %.4f seconds\n", time_read);
    printf("Constructing CSR:         %.4f seconds\n", time_csr);
    printf("Counting (Kernel):      %.4f seconds\n", time_count);
    printf("Totale Time:            %.4f seconds\n", time_read + time_csr + time_count);

    // Clean-up
    free(edges);
    free(row_ptr);
    free(col_idx);

    return 0;
}
