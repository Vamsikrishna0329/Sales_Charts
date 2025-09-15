import React from "react";

export default function ChartRenderer({ data, columns, initialViz }) {
  // Function to render data as a table
  const renderTable = () => {
    if (!data || data.length === 0) {
      return <div>No data available</div>;
    }
    
    // Convert data to array of arrays if it's an array of objects
    let rows = data;
    let cols = columns;
    
    if (data.length > 0 && typeof data[0] === 'object' && !Array.isArray(data[0])) {
      cols = Object.keys(data[0]);
      rows = data.map(row => cols.map(col => row[col]));
    }
    
    return (
      <div style={{ overflow: "auto", maxHeight: "500px" }}>
        <table style={{
          width: "100%",
          borderCollapse: "collapse",
          fontSize: "14px"
        }}>
          <thead>
            <tr>
              {cols.map((col, index) => (
                <th
                  key={index}
                  style={{
                    border: "1px solid #ddd",
                    padding: "8px",
                    backgroundColor: "#f2f2f2",
                    textAlign: "left"
                  }}
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                {row.map((cell, cellIndex) => (
                  <td
                    key={cellIndex}
                    style={{
                      border: "1px solid #ddd",
                      padding: "8px"
                    }}
                  >
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };
  
  // Function to render a line chart with forecasting
  const renderLineChart = () => {
    if (!data || data.length === 0) {
      return <div>No data available</div>;
    }
    
    // Convert data to array of objects if it's an array of arrays
    let chartData = data;
    if (data.length > 0 && Array.isArray(data[0])) {
      chartData = data.map(row => {
        const obj = {};
        columns.forEach((col, idx) => {
          obj[col] = row[idx];
        });
        return obj;
      });
    }
    
    // Check if this is category-based forecasting data
    const hasCategory = chartData.length > 0 && chartData[0].hasOwnProperty('category');
    
    if (hasCategory) {
      // Handle category-based forecasting
      return renderCategoryForecastChart(chartData);
    } else {
      // Handle regular forecasting
      return renderRegularForecastChart(chartData);
    }
  };
  
  // Function to render regular forecasting chart (historical vs forecast)
  const renderRegularForecastChart = (chartData) => {
    // Separate historical and forecast data if available
    const historicalData = chartData.filter(item => item.type === 'historical');
    const forecastData = chartData.filter(item => item.type === 'forecast');
    const allData = [...historicalData, ...forecastData];
    
    if (allData.length === 0) {
      return <div>No data available</div>;
    }
    
    // Get min and max values for scaling
    const values = allData.map(item => parseFloat(item.value) || 0);
    const maxValue = Math.max(...values);
    const minValue = Math.min(...values);
    const range = maxValue - minValue || 1;
    
    // Create points for the lines
    const historicalPoints = historicalData.map((item, index) => {
      const x = (index / (historicalData.length - 1 || 1)) * 260 + 20;
      const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
      return `${x},${y}`;
    }).join(" ");
    
    const forecastPoints = forecastData.map((item, index) => {
      const x = ((historicalData.length + index) / (allData.length - 1 || 1)) * 260 + 20;
      const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
      return `${x},${y}`;
    }).join(" ");
    
    // Combine all points for the X axis
    const allPoints = allData.map((item, index) => {
      const x = (index / (allData.length - 1 || 1)) * 260 + 20;
      return x;
    });
    
    return (
      <div style={{ padding: "20px" }}>
        <h3>{initialViz?.title || "Forecast Results"}</h3>
        <div style={{ position: "relative", width: "100%", height: "300px" }}>
          <svg width="100%" height="300" viewBox="0 0 300 300">
            {/* Grid lines */}
            {[0, 1, 2, 3, 4].map(i => (
              <line
                key={i}
                x1="20"
                y1={20 + i * 60}
                x2="280"
                y2={20 + i * 60}
                stroke="#eee"
                strokeWidth="1"
              />
            ))}
            
            {/* Y axis labels */}
            {[0, 1, 2, 3, 4].map(i => {
              const value = maxValue - (i * (range / 4));
              return (
                <text
                  key={i}
                  x="15"
                  y={25 + i * 60}
                  fontSize="10"
                  textAnchor="end"
                >
                  {value.toFixed(1)}
                </text>
              );
            })}
            
            {/* Historical line */}
            {historicalPoints && (
              <polyline
                fill="none"
                stroke="#4f46e5"
                strokeWidth="2"
                points={historicalPoints}
              />
            )}
            
            {/* Forecast line (dashed) */}
            {forecastPoints && (
              <polyline
                fill="none"
                stroke="#ef4444"
                strokeWidth="2"
                strokeDasharray="5,5"
                points={forecastPoints}
              />
            )}
            
            {/* Historical points */}
            {historicalData.map((item, index) => {
              const x = (index / (historicalData.length - 1 || 1)) * 260 + 20;
              const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
              
              return (
                <circle
                  key={`hist-${index}`}
                  cx={x}
                  cy={y}
                  r="4"
                  fill="#4f46e5"
                />
              );
            })}
            
            {/* Forecast points */}
            {forecastData.map((item, index) => {
              const x = ((historicalData.length + index) / (allData.length - 1 || 1)) * 260 + 20;
              const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
              
              return (
                <circle
                  key={`forecast-${index}`}
                  cx={x}
                  cy={y}
                  r="4"
                  fill="#ef4444"
                />
              );
            })}
          </svg>
        </div>
        
        {/* X axis labels */}
        <div style={{
          display: "flex",
          justifyContent: "space-between",
          width: "260px",
          marginLeft: "20px",
          fontSize: "12px"
        }}>
          {allData.length > 0 && (
            <>
              <div>{allData[0].date ? new Date(allData[0].date).getFullYear() : ''}</div>
              <div>{allData[Math.floor(allData.length/2)].date ? new Date(allData[Math.floor(allData.length/2)].date).getFullYear() : ''}</div>
              <div>{allData[allData.length-1].date ? new Date(allData[allData.length-1].date).getFullYear() : ''}</div>
            </>
          )}
        </div>
        
        {/* Legend */}
        <div style={{
          display: "flex",
          justifyContent: "center",
          gap: "20px",
          marginTop: "20px"
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: "5px" }}>
            <div style={{ width: "20px", height: "3px", backgroundColor: "#4f46e5" }}></div>
            <span>Historical</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "5px" }}>
            <div style={{ width: "20px", height: "3px", backgroundColor: "#ef4444", borderStyle: "dashed" }}></div>
            <span>Forecast</span>
          </div>
        </div>
      </div>
    );
  };
  
  // Function to render category-based forecasting chart
  const renderCategoryForecastChart = (chartData) => {
    // Group data by category
    const categories = [...new Set(chartData.map(item => item.category))];
    const groupedData = {};
    
    categories.forEach(category => {
      groupedData[category] = chartData.filter(item => item.category === category);
    });
    
    // Get all unique dates for X axis
    const allDates = [...new Set(chartData.map(item => item.date))].sort();
    
    // Get min and max values for scaling
    const values = chartData.map(item => parseFloat(item.value) || 0);
    const maxValue = Math.max(...values);
    const minValue = Math.min(...values);
    const range = maxValue - minValue || 1;
    
    // Define colors for different categories
    const colors = [
      "#4f46e5", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6",
      "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#64748b"
    ];
    
    return (
      <div style={{ padding: "20px" }}>
        <h3>{initialViz?.title || "Category Forecast Results"}</h3>
        <div style={{ position: "relative", width: "100%", height: "300px" }}>
          <svg width="100%" height="300" viewBox="0 0 300 300">
            {/* Grid lines */}
            {[0, 1, 2, 3, 4].map(i => (
              <line
                key={i}
                x1="20"
                y1={20 + i * 60}
                x2="280"
                y2={20 + i * 60}
                stroke="#eee"
                strokeWidth="1"
              />
            ))}
            
            {/* Y axis labels */}
            {[0, 1, 2, 3, 4].map(i => {
              const value = maxValue - (i * (range / 4));
              return (
                <text
                  key={i}
                  x="15"
                  y={25 + i * 60}
                  fontSize="10"
                  textAnchor="end"
                >
                  {value.toFixed(1)}
                </text>
              );
            })}
            
            {/* Lines for each category */}
            {categories.map((category, catIndex) => {
              const color = colors[catIndex % colors.length];
              
              // Separate historical and forecast data for this category
              const categoryData = groupedData[category];
              const historicalData = categoryData.filter(item => item.type === 'historical');
              const forecastData = categoryData.filter(item => item.type === 'forecast');
              
              // Create points for the lines
              const historicalPoints = historicalData.map((item, index) => {
                const dateIndex = allDates.indexOf(item.date);
                const x = (dateIndex / (allDates.length - 1 || 1)) * 260 + 20;
                const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
                return `${x},${y}`;
              }).join(" ");
              
              const forecastPoints = forecastData.map((item, index) => {
                const dateIndex = allDates.indexOf(item.date);
                const x = (dateIndex / (allDates.length - 1 || 1)) * 260 + 20;
                const y = 280 - ((parseFloat(item.value) - minValue) / range) * 240;
                return `${x},${y}`;
              }).join(" ");
              
              return (
                <g key={category}>
                  {/* Historical line */}
                  {historicalPoints && (
                    <polyline
                      fill="none"
                      stroke={color}
                      strokeWidth="2"
                      points={historicalPoints}
                    />
                  )}
                  
                  {/* Forecast line (dashed) */}
                  {forecastPoints && (
                    <polyline
                      fill="none"
                      stroke={color}
                      strokeWidth="2"
                      strokeDasharray="5,5"
                      points={forecastPoints}
                    />
                  )}
                </g>
              );
            })}
          </svg>
        </div>
        
        {/* X axis labels */}
        <div style={{
          display: "flex",
          justifyContent: "space-between",
          width: "260px",
          marginLeft: "20px",
          fontSize: "12px"
        }}>
          {allDates.length > 0 && (
            <>
              <div>{allDates[0] ? new Date(allDates[0]).getFullYear() : ''}</div>
              <div>{allDates[Math.floor(allDates.length/2)] ? new Date(allDates[Math.floor(allDates.length/2)]).getFullYear() : ''}</div>
              <div>{allDates[allDates.length-1] ? new Date(allDates[allDates.length-1]).getFullYear() : ''}</div>
            </>
          )}
        </div>
        
        {/* Legend */}
        <div style={{
          display: "flex",
          justifyContent: "center",
          flexWrap: "wrap",
          gap: "15px",
          marginTop: "20px"
        }}>
          {categories.map((category, index) => (
            <div key={category} style={{ display: "flex", alignItems: "center", gap: "5px" }}>
              <div style={{
                width: "20px",
                height: "3px",
                backgroundColor: colors[index % colors.length]
              }}></div>
              <span>{category}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };
  
  return (
    <div style={{
      border: "1px solid #e5e7eb",
      borderRadius: 12,
      padding: 16,
      background: "#fff",
      minHeight: "300px"
    }}>
      {/* Always show the chart visualization */}
      <div style={{ marginBottom: "20px" }}>
        {(data && data.length > 0 && data[0].hasOwnProperty('type')) ? renderLineChart() :
          (initialViz?.type === "line" ? renderSimpleLineChart(data, columns, initialViz) :
          (initialViz?.type === "bar" ? renderBarChart(data, columns, initialViz) :
          (initialViz?.type === "pie" ? renderPieChart(data, columns, initialViz) : renderTable())))}
      </div>
      
      {/* Always show the data table below the chart */}
      {data && data.length > 0 && (
        <div>
          <h3>Data Table</h3>
          {renderTable()}
        </div>
      )}
    </div>
  );
}

// Function to render a simple line chart for regular data
function renderSimpleLineChart(data, columns, initialViz) {
  if (!data || data.length === 0) {
    return <div>No data available</div>;
  }
  
  // Convert data to array of objects if it's an array of arrays
  let chartData = data;
  if (data.length > 0 && Array.isArray(data[0])) {
    chartData = data.map(row => {
      const obj = {};
      columns.forEach((col, idx) => {
        obj[col] = row[idx];
      });
      return obj;
    });
  }
  
  // Get x and y column names from initialViz or fallback to first two columns
  const xColumn = initialViz?.x || columns[0];
  const yColumn = initialViz?.y || columns[1];
  
  // Get min and max values for scaling
  const xValues = chartData.map(item => item[xColumn]);
  const yValues = chartData.map(item => parseFloat(item[yColumn]) || 0);
  
  const maxValue = Math.max(...yValues);
  const minValue = Math.min(...yValues);
  const range = maxValue - minValue || 1;
  
  // Create points for the line
  const points = chartData.map((item, index) => {
    const x = (index / (chartData.length - 1 || 1)) * 260 + 20;
    const y = 280 - ((parseFloat(item[yColumn]) - minValue) / range) * 240;
    return `${x},${y}`;
  }).join(" ");
  
  return (
    <div style={{ padding: "20px" }}>
      <h3>{initialViz?.title || "Chart Results"}</h3>
      <div style={{ position: "relative", width: "100%", height: "300px" }}>
        <svg width="100%" height="300" viewBox="0 0 300 300">
          {/* Grid lines */}
          {[0, 1, 2, 3, 4].map(i => (
            <line
              key={i}
              x1="20"
              y1={20 + i * 60}
              x2="280"
              y2={20 + i * 60}
              stroke="#eee"
              strokeWidth="1"
            />
          ))}
          
          {/* Y axis labels */}
          {[0, 1, 2, 3, 4].map(i => {
            const value = maxValue - (i * (range / 4));
            return (
              <text
                key={i}
                x="15"
                y={25 + i * 60}
                fontSize="10"
                textAnchor="end"
              >
                {value.toFixed(1)}
              </text>
            );
          })}
          
          {/* Line */}
          {points && (
            <polyline
              fill="none"
              stroke="#4f46e5"
              strokeWidth="2"
              points={points}
            />
          )}
          
          {/* Points */}
          {chartData.map((item, index) => {
            const x = (index / (chartData.length - 1 || 1)) * 260 + 20;
            const y = 280 - ((parseFloat(item[yColumn]) - minValue) / range) * 240;
            
            return (
              <circle
                key={index}
                cx={x}
                cy={y}
                r="4"
                fill="#4f46e5"
              />
            );
          })}
        </svg>
      </div>
      
      {/* X axis labels */}
      <div style={{
        display: "flex",
        justifyContent: "space-between",
        width: "260px",
        marginLeft: "20px",
        fontSize: "12px"
      }}>
        {chartData.length > 0 && (
          <>
            <div>{chartData[0][xColumn]}</div>
            <div>{chartData[Math.floor(chartData.length/2)][xColumn]}</div>
            <div>{chartData[chartData.length-1][xColumn]}</div>
          </>
        )}
      </div>
    </div>
  );
}

// Function to render a bar chart for regular data
function renderBarChart(data, columns, initialViz) {
  if (!data || data.length === 0) {
    return <div>No data available</div>;
  }
  
  // Convert data to array of objects if it's an array of arrays
  let chartData = data;
  if (data.length > 0 && Array.isArray(data[0])) {
    chartData = data.map(row => {
      const obj = {};
      columns.forEach((col, idx) => {
        obj[col] = row[idx];
      });
      return obj;
    });
  }
  
  // Get x and y column names from initialViz or fallback to first two columns
  const xColumn = initialViz?.x || columns[0];
  const yColumn = initialViz?.y || columns[1];
  
  // Get min and max values for scaling
  const yValues = chartData.map(item => parseFloat(item[yColumn]) || 0);
  const maxValue = Math.max(...yValues);
  const minValue = Math.min(...yValues);
  const range = maxValue - minValue || 1;
  
  // Calculate bar width and spacing
  const barWidth = Math.min(40, 260 / chartData.length);
  const spacing = Math.max(5, (260 - (barWidth * chartData.length)) / (chartData.length + 1));
  
  return (
    <div style={{ padding: "20px" }}>
      <h3>{initialViz?.title || "Chart Results"}</h3>
      <div style={{ position: "relative", width: "100%", height: "300px" }}>
        <svg width="100%" height="300" viewBox="0 0 300 300">
          {/* Grid lines */}
          {[0, 1, 2, 3, 4].map(i => (
            <line
              key={i}
              x1="20"
              y1={20 + i * 60}
              x2="280"
              y2={20 + i * 60}
              stroke="#eee"
              strokeWidth="1"
            />
          ))}
          
          {/* Y axis labels */}
          {[0, 1, 2, 3, 4].map(i => {
            const value = maxValue - (i * (range / 4));
            return (
              <text
                key={i}
                x="15"
                y={25 + i * 60}
                fontSize="10"
                textAnchor="end"
              >
                {value.toFixed(1)}
              </text>
            );
          })}
          
          {/* Bars */}
          {chartData.map((item, index) => {
            const x = 20 + (index * (barWidth + spacing));
            const barHeight = ((parseFloat(item[yColumn]) - minValue) / range) * 240;
            const y = 280 - barHeight;
            
            return (
              <g key={index}>
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barHeight}
                  fill="#4f46e5"
                />
                {/* Bar value label */}
                <text
                  x={x + barWidth / 2}
                  y={y - 5}
                  fontSize="10"
                  textAnchor="middle"
                >
                  {parseFloat(item[yColumn]).toFixed(1)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
      
      {/* X axis labels */}
      <div style={{
        display: "flex",
        justifyContent: "space-between",
        width: "260px",
        marginLeft: "20px",
        fontSize: "12px"
      }}>
        {chartData.length > 0 && (
          <>
            <div>{chartData[0][xColumn]}</div>
            <div>{chartData[Math.floor(chartData.length/2)][xColumn]}</div>
            <div>{chartData[chartData.length-1][xColumn]}</div>
          </>
        )}
      </div>
    </div>
  );
}

// Function to render a pie chart for categorical data
function renderPieChart(data, columns, initialViz) {
  if (!data || data.length === 0) {
    return <div>No data available</div>;
  }
  
  // Convert data to array of objects if it's an array of arrays
  let chartData = data;
  if (data.length > 0 && Array.isArray(data[0])) {
    chartData = data.map(row => {
      const obj = {};
      columns.forEach((col, idx) => {
        obj[col] = row[idx];
      });
      return obj;
    });
  }
  
  // Get x and y column names from initialViz or fallback to first two columns
  const xColumn = initialViz?.x || columns[0];
  const yColumn = initialViz?.y || columns[1];
  
  // Process data for pie chart
  const pieData = chartData.map(item => ({
    label: String(item[xColumn]),
    value: parseFloat(item[yColumn]) || 0
  }));
  
  // Calculate total for percentages
  const total = pieData.reduce((sum, item) => sum + item.value, 0);
  
  // Filter out zero values for better visualization
  const filteredData = pieData.filter(item => item.value > 0);
  
  if (filteredData.length === 0) {
    return <div>No valid data to display</div>;
  }
  
  // Define colors for pie slices
  const colors = [
    "#4f46e5", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6",
    "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#64748b",
    "#0ea5e9", "#8b5cf6", "#d946ef", "#e11d48", "#f43f5e"
  ];
  
  // Calculate pie chart dimensions
  const size = 250;
  const center = size / 2;
  const radius = Math.min(size, size) / 2 - 20;
  
  // Calculate angles for each slice
  let cumulativePercentage = 0;
  
  const slices = filteredData.map((item, index) => {
    const percentage = (item.value / total) * 100;
    const startAngle = (cumulativePercentage / 100) * (2 * Math.PI);
    cumulativePercentage += percentage;
    const endAngle = (cumulativePercentage / 100) * (2 * Math.PI);
    
    // Calculate coordinates for the slice
    const x1 = center + radius * Math.sin(startAngle);
    const y1 = center - radius * Math.cos(startAngle);
    const x2 = center + radius * Math.sin(endAngle);
    const y2 = center - radius * Math.cos(endAngle);
    
    // Determine if slice is large (more than 50%)
    const largeArcFlag = percentage > 50 ? 1 : 0;
    
    // Create path for the slice
    const pathData = [
      `M ${center} ${center}`,
      `L ${x1} ${y1}`,
      `A ${radius} ${radius} 0 ${largeArcFlag} 1 ${x2} ${y2}`,
      "Z"
    ].join(" ");
    
    // Calculate position for label
    const labelAngle = startAngle + (endAngle - startAngle) / 2;
    const labelRadius = radius * 0.7;
    const labelX = center + labelRadius * Math.sin(labelAngle);
    const labelY = center - labelRadius * Math.cos(labelAngle);
    
    return {
      ...item,
      pathData,
      color: colors[index % colors.length],
      labelX,
      labelY,
      percentage
    };
  });
  
  return (
    <div style={{ padding: "20px" }}>
      <h3>{initialViz?.title || "Distribution"}</h3>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
        <div style={{ position: "relative", width: "300px", height: "300px" }}>
          <svg width="100%" height="100%" viewBox={`0 0 ${size} ${size}`}>
            {slices.map((slice, index) => (
              <g key={index}>
                <path
                  d={slice.pathData}
                  fill={slice.color}
                  stroke="#fff"
                  strokeWidth="2"
                  style={{
                    transition: "all 0.3s ease",
                    transformOrigin: `${center}px ${center}px`,
                    filter: "drop-shadow(0 2px 4px rgba(0,0,0,0.1))"
                  }}
                  onMouseEnter={(e) => {
                    e.target.style.transform = "scale(1.05)";
                    e.target.style.filter = "drop-shadow(0 4px 8px rgba(0,0,0,0.15))";
                  }}
                  onMouseLeave={(e) => {
                    e.target.style.transform = "scale(1)";
                    e.target.style.filter = "drop-shadow(0 2px 4px rgba(0,0,0,0.1))";
                  }}
                />
                {slice.percentage > 5 && (
                  <text
                    x={slice.labelX}
                    y={slice.labelY}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    fill="#fff"
                    fontSize="12"
                    fontWeight="bold"
                    style={{
                      textShadow: "1px 1px 2px rgba(0,0,0,0.3)"
                    }}
                  >
                    {slice.percentage.toFixed(1)}%
                  </text>
                )}
              </g>
            ))}
          </svg>
        </div>
        
        {/* Legend */}
        <div style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: "12px",
          marginTop: "20px",
          maxWidth: "350px"
        }}>
          {slices.map((slice, index) => (
            <div
              key={index}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                padding: "4px 8px",
                borderRadius: "4px",
                background: "rgba(0,0,0,0.03)",
                transition: "all 0.2s ease"
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.background = "rgba(0,0,0,0.08)";
                e.currentTarget.style.transform = "translateY(-2px)";
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.background = "rgba(0,0,0,0.03)";
                e.currentTarget.style.transform = "translateY(0)";
              }}
            >
              <div style={{
                width: "12px",
                height: "12px",
                backgroundColor: slice.color,
                borderRadius: "2px"
              }}></div>
              <span style={{
                fontSize: "11px",
                fontWeight: 500,
                color: "#374151"
              }}>
                {slice.label} ({slice.value})
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
