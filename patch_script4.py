import re

file_path = r'd:\cherryiot\cherryspc_package\cherry-precisions-product\CHERRY_SPC.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# The old short_stdev block in RunChatPage
old_block = r'''                    # Calculate Range for short-term capability using subgroup size of 5 \(10 subgroups\)
                    subgroup_size = 5
                    ranges = \[\]
                    for i in range\(0, total_n - total_n % subgroup_size, subgroup_size\):
                        subgroup = all_y\[i:i\+subgroup_size\]
                        ranges\.append\(max\(subgroup\) - min\(subgroup\)\)
                        
                    r_bar = sum\(ranges\) / len\(ranges\) if ranges else 0
                    short_stdev = r_bar / 2\.326 # d2 for n=5 is 2\.326'''

# The new short_stdev block matching ReportPage logic exactly
new_block = '''                    # Calculate Range for short-term capability
                    # Match ReportPage SPC logic precisely (subgroup_size=10, transposed col ranges)
                    subgroup_size = 10
                    rows = [all_y[i:i + subgroup_size]
                            for i in range(0, len(all_y), subgroup_size)
                            if len(all_y[i:i + subgroup_size]) == subgroup_size]
                    
                    if rows:
                        cols = list(zip(*rows))
                        col_ranges = [max(c) - min(c) for c in cols]
                        r_bar = sum(col_ranges) / len(col_ranges)
                        short_stdev = r_bar / 3.078 # d2 for n=10 is 3.078
                    else:
                        short_stdev = float('inf')'''

content = re.sub(old_block, new_block, content)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print("File successfully patched with ReportPage SPC logic.")
