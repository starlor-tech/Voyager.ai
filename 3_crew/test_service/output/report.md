The problem described is a classic example of the **Fractional Knapsack Problem**. The optimal solution for this problem is achieved using a **greedy approach**.

Here are the steps to implement the optimal solution:

*   **Calculate Value-to-Weight Ratio:** For each of the `n` grain varieties, compute its value per unit of weight. This is done by dividing the `valuei` by `weighti` for each grain type.
    *   Ratio for grain `i` = `valuei` / `weighti`

*   **Sort Grains:** Arrange all the grain varieties in descending order based on their calculated value-to-weight ratios. Grains with a higher ratio should be considered first.

*   **Greedy Selection and Filling the Sack:**
    1.  Initialize the `total_value` in the sack to 0 and the `remaining_capacity` of the sack to `w`.
    2.  Iterate through the sorted list of grains (from highest ratio to lowest).
    3.  For the current grain:
        *   **If the entire grain can fit:** If `weighti` <= `remaining_capacity`, take the whole grain.
            *   Add `valuei` to `total_value`.
            *   Subtract `weighti` from `remaining_capacity`.
        *   **If only a fraction of the grain can fit:** If `weighti` > `remaining_capacity`, take only the portion of the grain that fills the remaining capacity.
            *   Calculate the fraction: `fraction = remaining_capacity / weighti`.
            *   Add `fraction * valuei` to `total_value`.
            *   Set `remaining_capacity` to 0.
            *   Since the sack is now full, stop the process.

*   **Output:** The final `total_value` will be the maximum worth of grain that can be filled in the sack. This value should be formatted to two decimal places as required.

**Why this is optimal:**
The greedy choice property holds for the fractional knapsack problem. By always picking the item with the highest value per unit of weight, we ensure that we are maximizing the value gained for every unit of weight we add to the sack. When we can't take a full item, taking the largest possible fraction of the item with the highest remaining value density is still the best local choice, which leads to the global optimum. The large capacity `w` does not change the fundamental greedy strategy.

**Example Walkthrough (as provided):**
*   `w` (sack capacity): 12
*   `n` (number of grains): 4
*   Grains: [(5, 20), (8, 20), (4, 15), (5, 8)]

1.  **Calculate Ratios:**
    *   Grain 1: (5kg, ₹20) -> Ratio = 20 / 5 = 4.0
    *   Grain 2: (8kg, ₹20) -> Ratio = 20 / 8 = 2.5
    *   Grain 3: (4kg, ₹15) -> Ratio = 15 / 4 = 3.75
    *   Grain 4: (5kg, ₹8)  -> Ratio = 8 / 5 = 1.6

2.  **Sort by Ratio (Descending):**
    *   Grain 1: (5kg, ₹20), Ratio = 4.0
    *   Grain 3: (4kg, ₹15), Ratio = 3.75
    *   Grain 2: (8kg, ₹20), Ratio = 2.5
    *   Grain 4: (5kg, ₹8),  Ratio = 1.6

3.  **Greedy Filling (Sack capacity = 12):**
    *   **Take Grain 1:**
        *   Weight = 5kg, Value = ₹20.
        *   Fits entirely (5 <= 12).
        *   `total_value` = 20
        *   `remaining_capacity` = 12 - 5 = 7kg
    *   **Take Grain 3:**
        *   Weight = 4kg, Value = ₹15.
        *   Fits entirely (4 <= 7).
        *   `total_value` = 20 + 15 = 35
        *   `remaining_capacity` = 7 - 4 = 3kg
    *   **Take a Fraction of Grain 2:**
        *   Weight = 8kg, Value = ₹20.
        *   Does not fit entirely (8 > 3).
        *   `remaining_capacity` = 3kg.
        *   Fraction to take = `remaining_capacity` / `weighti` = 3 / 8.
        *   Value from this fraction = (3 / 8) * 20 = 7.5.
        *   `total_value` = 35 + 7.5 = 42.5.
        *   `remaining_capacity` = 3 - 3 = 0kg. Sack is full.

*   **Output:** 42.50