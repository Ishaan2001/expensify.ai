import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell, LabelList } from 'recharts';
import { CategorizedExpense, ExpenseCategory } from '../types';
import { CATEGORY_COLORS } from '../constants';

interface WaterfallChartProps {
  data: CategorizedExpense[];
  title: string;
  lastModified?: Date | null;
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-neutral-800 p-2 border border-neutral-700 rounded">
        <p className="label text-neutral-200">{`${label} : ₹${payload[0].value.toLocaleString()}`}</p>
      </div>
    );
  }
  return null;
};

const WaterfallChart: React.FC<WaterfallChartProps> = ({ data, title, lastModified }) => {
  return (
    <div className="bg-neutral-900 p-4 sm:p-6 rounded-lg shadow-lg">
      <h2 className="text-xl font-bold mb-1 text-neutral-200">{title}</h2>
      {lastModified && <p className="text-xs text-neutral-500 mb-4">Last Upload: {lastModified.toLocaleString()}</p>}
      <div style={{ width: '100%', height: 300 }}>
        <ResponsiveContainer>
          <BarChart
            data={data}
            margin={{ top: 5, right: 65, left: 20, bottom: 5 }}
            layout="vertical"
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#262626" />
            <XAxis type="number" stroke="#737373" tickFormatter={(value) => `₹${Number(value) / 1000}k`} />
            <YAxis type="category" dataKey="name" stroke="#737373" width={120} tick={{ fontSize: 12 }} />
            <Tooltip content={<CustomTooltip />} cursor={{fill: '#262626'}}/>
            <Legend />
            <Bar dataKey="Amount" name="Expenses">
              <LabelList dataKey="Amount" position="right" style={{ fill: '#a3a3a3', fontSize: 12 }} formatter={(value: number) => `₹${Math.round(value).toLocaleString()}`} />
              {data.map((entry, index) => {
                const color = entry.name === 'Total' 
                  ? '#ffffff' // White for Total
                  : CATEGORY_COLORS[entry.name as ExpenseCategory] || '#6b7280'; // Rainbow colors for categories
                return <Cell key={`cell-${index}`} fill={color} />;
              })}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default WaterfallChart;